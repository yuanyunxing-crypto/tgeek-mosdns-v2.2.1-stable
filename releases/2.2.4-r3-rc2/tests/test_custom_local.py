import importlib.machinery
import importlib.util
import json
import pathlib
import subprocess
import tempfile
import unittest
import shutil

BASE = pathlib.Path(__file__).resolve().parents[1]

def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module

custom = load("tgeek_custom_local", BASE / "tgeek-mosdns-custom-local")
luci = load("tgeek_luci_integration", BASE / "luci" / "tgeek-mosdns-luci-integration.py")

RULES_FIXTURE = """'use strict';
'require form';
'require fs';
'require ui';
'require view';
return view.extend({
\trender() {
\t\tconst m = new form.Map('mosdns');
\t\tconst s = m.section(form.TypedSection);
\t\tconst rules = [
\t\t\t{ name: 'one' }
\t\t];

\t\trules.forEach(rule => {
\t\t\tconst o = s.taboption(rule.name, form.TextValue, '_x');
\t\t\to.write = function(section_id, formvalue) {
\t\t\t\treturn this.cfgvalue(section_id).then(value => {
\t\t\t\t\tconst content = (formvalue && formvalue.trim()) ? formvalue.trim().replace(/\\r\\n/g, '\\n') + '\\n' : '';
\t\t\t\t\treturn fs.write(rule.file, content).catch(handleSaveError);
\t\t\t\t});
\t\t\t};
\t\t\to.remove = () => fs.write(rule.file, '').catch(handleSaveError);
\t\t});
\t\treturn m.render();
\t}
});
"""

MINIFIED_RULES_FIXTURE = """'use strict';'require form';'require fs';'require ui';'require view';return view.extend({render(){const m=new form.Map('mosdns',_('Rule Settings'));const s=m.section(form.TypedSection);const handleSaveError=e=>{ui.addNotification(null,E('p',_('Unable to save contents: %s').format(e.message)));};const rules=[{name:'whitelist',title:_('White Lists'),file:'/etc/mosdns/rule/whitelist.txt',desc:'x'},{name:'blocklist',title:_('Block Lists'),file:'/etc/mosdns/rule/blocklist.txt',desc:'y'}];rules.forEach(rule=>{s.tab(rule.name,rule.title);const o=s.taboption(rule.name,form.TextValue,'_'+rule.name,null,rule.desc);o.rows=25;o.cfgvalue=()=>fs.trimmed(rule.file).catch(()=>'');o.write=function(section_id,formvalue){return this.cfgvalue(section_id).then(value=>{if(value===formvalue){return;}const content=(formvalue&&formvalue.trim())?formvalue.trim().replace(/\\r\\n/g,'\\n')+'\\n':'';return fs.write(rule.file,content).catch(handleSaveError);});};o.remove=()=>fs.write(rule.file,'').catch(handleSaveError);});return m.render();},handleSaveApply(ev){return this.handleSave(ev).then(()=>{window.location.reload();});},handleReset:null});"""

class FakeRunner:
    def __init__(self, root, fail_verify_after_restart=False, mutate_upstream=False, fail_ports_after_restart=False):
        self.root = root
        self.verify_count = 0
        self.restart_count = 0
        self.fail_verify_after_restart = fail_verify_after_restart
        self.mutate_upstream = mutate_upstream
        self.fail_ports_after_restart = fail_ports_after_restart

    def __call__(self, cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT):
        name = pathlib.Path(cmd[0]).name
        if name == "uci":
            return subprocess.CompletedProcess(cmd, 0, "53\n")
        if name == "nslookup":
            qtype = next((x for x in cmd if x.startswith("-type=")), "-type=A").split("=", 1)[1]
            answer = "Address: 0.0.0.0\n" if qtype == "A" else "Address: ::\n"
            return subprocess.CompletedProcess(cmd, 0, "Name: ad.test\n" + answer)
        if name == "tgeek-mosdns-ports":
            if self.fail_ports_after_restart and self.restart_count == 1:
                return subprocess.CompletedProcess(cmd, 1, "simulated port topology failure")
            return subprocess.CompletedProcess(cmd, 0, "PASS")
        if name == "tgeek-mosdns":
            if cmd[1] == "verify":
                self.verify_count += 1
                if self.fail_verify_after_restart and self.restart_count == 1 and self.verify_count == 2:
                    return subprocess.CompletedProcess(cmd, 1, "simulated verification failure")
                return subprocess.CompletedProcess(cmd, 0, "PASS")
            return subprocess.CompletedProcess(cmd, 0, "PASS")
        if name == "mosdns":
            if cmd[1] == "restart":
                self.restart_count += 1
                custom_path = self.root / custom.CUSTOM.lstrip("/")
                trusted_path = self.root / custom.TRUSTED.lstrip("/")
                trusted_path.parent.mkdir(parents=True, exist_ok=True)
                trusted_path.write_text(custom_path.read_text() if custom_path.exists() else "", encoding="utf-8")
                if self.mutate_upstream and self.restart_count == 1:
                    live = self.root / custom.LIVE.lstrip("/")
                    cfg = json.loads(live.read_text())
                    for plugin in cfg["plugins"]:
                        if plugin.get("tag") == "forward_remote":
                            plugin["args"]["upstreams"] = [{"addr": "tls://203.0.113.1"}]
                    live.write_text(json.dumps(cfg), encoding="utf-8")
                return subprocess.CompletedProcess(cmd, 0, "restarted")
        return subprocess.CompletedProcess(cmd, 0, "")


def make_root(root):
    for path in (
        "etc/config/mosdns", "etc/config/dhcp", "etc/config/nikki",
        "etc/config/network", "etc/config/firewall",
        "etc/init.d/mosdns", "etc/mosdns/rule/whitelist.txt",
        "etc/mosdns/rule/tgeek-force-local-custom.txt", "var/etc/mosdns.json",
        "var/etc/tgeek-mosdns-trusted.txt", "sbin/uci", "usr/bin/nslookup",
        "usr/bin/tgeek-mosdns",
    ):
        p = root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        if path.endswith("mosdns.json"):
            plugins = [
                {"tag": "forward_local", "type": "forward", "args": {"upstreams": [{"addr": "https://dns.alidns.com/dns-query"}]}},
                {"tag": "forward_remote", "type": "forward", "args": {"upstreams": [{"addr": "tls://8.8.8.8"}]}},
                {"tag": "tgeek_trusted", "type": "domain_set", "args": {"files": [custom.TRUSTED]}},
                {"tag": "query_is_tgeek_trusted", "type": "sequence", "args": [{"matches": "qname $tgeek_trusted"}, {"exec": "$forward_local"}]},
                {"tag": "main_sequence", "type": "sequence", "args": [{"exec": "$query_is_tgeek_trusted"}]},
            ]
            p.write_text(json.dumps({"plugins": plugins}), encoding="utf-8")
        elif path.endswith("tgeek-force-local-custom.txt"):
            p.write_text("domain:old.example.com\n", encoding="utf-8")
        elif path.endswith("tgeek-mosdns-trusted.txt"):
            p.write_text("domain:old.example.com\n", encoding="utf-8")
        else:
            p.write_text("stable\n", encoding="utf-8")


class CustomRuleTests(unittest.TestCase):
    def test_normalize_and_deduplicate(self):
        result = custom.normalize_rules("# comment\nExample.COM\ndomain:example.com\nfull:Host.Example.com.\n")
        self.assertEqual(result, "# comment\ndomain:example.com\nfull:host.example.com\n")

    def test_reject_invalid_rules(self):
        for rule in ("*.example.com", "http://example.com", "192.0.2.1", "domain:bad..example.com", "domain:localhost"):
            with self.subTest(rule=rule), self.assertRaises(custom.CustomLocalError):
                custom.normalize_rules(rule)

    def test_apply_and_manual_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            make_root(root)
            stage = root / "tmp" / "tgeek-domain-test" / "source"
            stage.parent.mkdir(parents=True)
            stage.write_text("domain:new.example.com\nfull:host.new.example.com\n", encoding="utf-8")
            runner = FakeRunner(root)
            message = custom.apply_transaction(stage, root=root, runner=runner, wait_seconds=0)
            self.assertIn("已应用并通过验证", message)
            self.assertIn("domain:new.example.com", (root / custom.CUSTOM.lstrip("/")).read_text())
            self.assertEqual(custom.rollback_latest(root=root, runner=runner).startswith("已恢复上一版"), True)
            self.assertEqual((root / custom.CUSTOM.lstrip("/")).read_text(), "domain:old.example.com\n")
            self.assertEqual((root / "etc/config/nikki").read_text(), "stable\n")

    def test_failed_verify_automatically_rolls_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            make_root(root)
            stage = root / "tmp" / "tgeek-domain-test" / "source"
            stage.parent.mkdir(parents=True)
            stage.write_text("domain:new.example.com\n", encoding="utf-8")
            runner = FakeRunner(root, fail_verify_after_restart=True)
            with self.assertRaisesRegex(custom.CustomLocalError, "已自动恢复原自定义规则"):
                custom.apply_transaction(stage, root=root, runner=runner, wait_seconds=0)
            self.assertEqual((root / custom.CUSTOM.lstrip("/")).read_text(), "domain:old.example.com\n")

    def test_port_topology_failure_automatically_rolls_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            make_root(root)
            stage = root / "tmp" / "tgeek-domain-test" / "source"
            stage.parent.mkdir(parents=True)
            stage.write_text("domain:new.example.com\n", encoding="utf-8")
            runner = FakeRunner(root, fail_ports_after_restart=True)
            with self.assertRaisesRegex(custom.CustomLocalError, "已自动恢复原自定义规则"):
                custom.apply_transaction(stage, root=root, runner=runner, wait_seconds=0)
            self.assertEqual((root / custom.CUSTOM.lstrip("/")).read_text(), "domain:old.example.com\n")

    def test_upstream_change_is_rejected_and_rolled_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            make_root(root)
            stage = root / "tmp" / "tgeek-domain-test" / "source"
            stage.parent.mkdir(parents=True)
            stage.write_text("domain:new.example.com\n", encoding="utf-8")
            runner = FakeRunner(root, mutate_upstream=True)
            with self.assertRaises(custom.CustomLocalError):
                custom.apply_transaction(stage, root=root, runner=runner, wait_seconds=0)
            self.assertEqual((root / custom.CUSTOM.lstrip("/")).read_text(), "domain:old.example.com\n")

    def test_luci_overlay_supports_minified_sbwm_rules_js(self):
        patched = luci.patch_rules(MINIFIED_RULES_FIXTURE)
        self.assertIn(luci.MARKER, patched)
        self.assertEqual(patched.count("name: 'tgeek_force_local'"), 1)
        self.assertIn("['custom-local','apply',stage]", patched)
        self.assertIn("['custom-local','rollback']", patched)
        self.assertIn("throw e", patched)
        if shutil.which("node"):
            js_test = pathlib.Path(tempfile.gettempdir()) / "tgeek-rules-minified-patched.js"
            js_test.write_text(patched, encoding="utf-8")
            subprocess.run([shutil.which("node"), "--check", str(js_test)], check=True, capture_output=True, text=True)

    def test_luci_overlay_still_supports_pretty_rules_js(self):
        patched = luci.patch_rules(RULES_FIXTURE)
        self.assertIn(luci.MARKER, patched)
        self.assertIn("自定义国内域名", patched)
        self.assertEqual(patched.count("name: 'tgeek_force_local'"), 1)

    def test_core_dispatches_custom_local_through_update_lock(self):
        source = (BASE / "tgeek-mosdns-v2.2.4-r3-rc2.sh").read_text(encoding="utf-8")
        self.assertRegex(source, r"custom-local\)\s+lock\s+shift")
        self.assertIn('/usr/bin/tgeek-mosdns-custom-local "$@"', source)

    def test_luci_acl_preserves_existing_rule_wildcards(self):
        source = json.dumps({"luci-app-mosdns": {
            "read": {"file": {"/etc/mosdns/rule/*": ["read"]}},
            "write": {"file": {"/etc/mosdns/rule/*": ["write"]}}
        }})
        result = json.loads(luci.patch_acl(source))["luci-app-mosdns"]
        self.assertIn("exec", result["read"]["file"]["/usr/bin/tgeek-mosdns"])
        self.assertIn("write", result["write"]["file"][luci.STAGE])
        self.assertIn("/etc/mosdns/rule/*", result["write"]["file"])

    def test_luci_overlay_is_idempotent_and_reversible(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            rules = root / luci.RULES.lstrip("/")
            acl = root / luci.ACL.lstrip("/")
            menu = root / "usr/share/luci/menu.d/luci-app-mosdns.json"
            rules.parent.mkdir(parents=True)
            acl.parent.mkdir(parents=True)
            menu.parent.mkdir(parents=True)
            rules.write_text(MINIFIED_RULES_FIXTURE, encoding="utf-8")
            acl.write_text(json.dumps({"luci-app-mosdns": {"read": {"file": {}}, "write": {"file": {}}}}), encoding="utf-8")
            menu.write_text('{"admin/services/mosdns/rules":{"action":{"type":"view","path":"mosdns/rules"}}}', encoding="utf-8")
            luci.ROOT = root
            before_rules = rules.read_bytes()
            before_acl = acl.read_bytes()
            before_menu = menu.read_bytes()
            self.assertIn("没有新增菜单", luci.install())
            patched = rules.read_text()
            self.assertIn(luci.MARKER, patched)
            self.assertIn("tgeek_force_local", patched)
            if shutil.which("node"):
                js_test = root / "rules-patched.js"
                js_test.write_text(patched, encoding="utf-8")
                subprocess.run([shutil.which("node"), "--check", str(js_test)], check=True, capture_output=True, text=True)
            self.assertEqual(luci.install(), "已安装 TGEEK 自定义国内域名页面扩展")
            group = json.loads(acl.read_text())["luci-app-mosdns"]
            self.assertIn("exec", group["read"]["file"]["/usr/bin/tgeek-mosdns"])
            self.assertIn("write", group["write"]["file"][luci.STAGE])
            self.assertIn("原版 MosDNS Rules 页面", luci.rollback())
            self.assertEqual(rules.read_bytes(), before_rules)
            self.assertEqual(acl.read_bytes(), before_acl)
            self.assertEqual(menu.read_bytes(), before_menu)

    def test_existing_rc2_generator_migration_removes_duplicate_epson(self):
        source = (BASE / "tgeek-mosdns-v2.2.4-r3-rc2.sh").read_text(encoding="utf-8")
        source = source.rsplit('case "${1:-}" in', 1)[0]
        legacy = """generate_config() {
    cat /etc/mosdns/rule/tgeek-force-local-custom.txt >> /var/etc/tgeek-mosdns-trusted.txt.new || return 1
    printf '\\ndomain:epsonconnect.com\\n' >> /var/etc/tgeek-mosdns-trusted.txt.new || return 1
    mv -f /var/etc/tgeek-mosdns-trusted.txt.new /var/etc/tgeek-mosdns-trusted.txt || return 1
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            work = pathlib.Path(tmp)
            (work / "patched").write_text(legacy, encoding="utf-8")
            shell = work / "test.sh"
            shell.write_text(source + f"\nWORK='{work}'\npatch_custom_local_generator\n", encoding="utf-8")
            subprocess.run(["sh", str(shell)], check=True, capture_output=True, text=True)
            migrated = (work / "patched").read_text(encoding="utf-8")
            self.assertIn("if [ -f /etc/mosdns/rule/tgeek-force-local-custom.txt ]; then", migrated)
            self.assertNotIn("epsonconnect.com", migrated)
            subprocess.run(["sh", str(shell)], check=True, capture_output=True, text=True)
            self.assertEqual((work / "patched").read_text(encoding="utf-8"), migrated)

    def test_core_does_not_hardcode_epson(self):
        source = (BASE / "tgeek-mosdns-v2.2.4-r3-rc2.sh").read_text(encoding="utf-8")
        self.assertNotIn("printf '\\ndomain:epsonconnect.com", source)
        self.assertNotIn("printf 'domain:epsonconnect.com", source)

if __name__ == "__main__":
    unittest.main()
