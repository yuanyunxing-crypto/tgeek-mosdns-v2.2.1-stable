import importlib.machinery,importlib.util, pathlib, unittest, tempfile, socket, threading, struct
from unittest.mock import patch
path=pathlib.Path(__file__).resolve().parents[1]
loader=importlib.machinery.SourceFileLoader('ports',str(path/'tgeek-mosdns-ports')); spec=importlib.util.spec_from_loader(loader.name,loader);m=importlib.util.module_from_spec(spec);loader.exec_module(m)

def rows(name,port,addr=':::'):
    return [(x,port,addr+str(port),name) for x in ('tcp','udp')]
def plugins(mode):
    port=5335 if mode=='A' else 53
    p={'main_sequence':{'tag':'main_sequence','args':[]}}
    for x in ['forward_local','forward_remote']:p[x]={'tag':x,'args':{'upstreams':[{'addr':'https://dns.example.com/dns-query'}]}}
    for proto in ('tcp','udp'):p[proto+'_server']={'type':proto+'_server','args':{'entry':'main_sequence','listen':'0.0.0.0:'+str(port)}}
    if mode=='C':
        p['tgeek_direct_local']={'args':[{'exec':'$forward_local'}]}
        for proto in ('tcp','udp'):p['tgeek_direct_'+proto]={'type':proto+'_server','args':{'entry':'tgeek_direct_local','listen':'127.0.0.1:5335'}}
    return p
class Tests(unittest.TestCase):
    def check(self,mode,extra=[]):
        port=5335 if mode=='A' else 53;d=53 if mode=='A' else 0
        r=rows('mosdns',port)+(rows('dnsmasq',53) if mode=='A' else rows('mosdns',5335) if mode=='C' else [])+extra
        values={'mosdns.config.configfile':str(m.LIVE),'mosdns.config.listen_port':str(port),'dhcp.x.port':str(d),'dhcp.x.noresolv':'1','dhcp.x.server':'127.0.0.1#5335','mosdns.config.tgeek_direct_dns':'1' if mode=='C' else '0'}
        with patch.object(m,'get',side_effect=lambda k,default='':values.get(k,default)),patch.object(m,'section',return_value='dhcp.x'),patch.object(m,'running',return_value=True),patch.object(m,'plugins',return_value=plugins(mode)),patch.object(m,'listeners',return_value=r):return m.topology()[0]
    def test_modes(self):
        for mode in 'ABC':self.assertEqual(self.check(mode),mode)
    def test_conflict(self):self.assertEqual(self.check('C',rows('dnsmasq',5335)),'unknown')
    def test_partial(self):self.assertFalse(m.owner([('udp',53,':::53','mosdns')],53,'mosdns'))
    def test_unknown_owner(self):self.assertFalse(m.owner(rows('mosdns',53)+[('tcp',53,':::53','other')],53,'mosdns'))
    def test_parse(self):self.assertEqual(m.listener_rows('tcp 0 0 :::53 :::* LISTEN 123/mosdns\nudp 0 0 127.0.0.1:53 0.0.0.0:* 123/mosdns'),[('tcp',53,':::53','mosdns'),('udp',53,'127.0.0.1:53','mosdns')])
    def test_generator(self):
        block=(path/'direct-generator.inc').read_text()
        with tempfile.TemporaryDirectory() as d:
            f=pathlib.Path(d)/'init';f.write_text('#!/bin/sh\nfoo() {\n    # plugin: udp_server\n    echo a\n}\n')
            with patch.object(m,'INIT',f):
                result=m.generator(block);self.assertEqual(result.count('TGEEK-DIRECT-DNS-R1'),1);f.write_text(result);self.assertEqual(m.generator(block),result)
                f.write_text(result.replace('127.0.0.1:5335','127.0.0.1:5336'));self.assertRaises(m.Error,m.generator,block)
    def test_nikki_preserve(self):
        self.assertRaises(m.Error,m.nikki_plan,'B',None,{'direct-nameserver':['udp://127.0.0.1:5335']})
        self.assertIsNone(m.nikki_plan('B',None,{'direct-nameserver':['223.5.5.5']}))
        self.assertEqual(m.nikki_plan('C','local',{}),['udp://127.0.0.1:5335'])
    def test_dns_queries(self):
        for tcp in (False,True):
            with socket.socket(socket.AF_INET,socket.SOCK_STREAM if tcp else socket.SOCK_DGRAM) as s:
                s.bind(('127.0.0.1',0));port=s.getsockname()[1]
                if tcp:s.listen(1)
                def reply(q):return q[:2]+struct.pack('!5H',0x8180,1,1,0,0)+q[12:]+b'\xc0\x0c'+struct.pack('!HHIH',1,1,60,4)+socket.inet_aton('1.2.3.4')
                def serve():
                    if tcp:
                        c,_=s.accept()
                        with c:
                            q=m.exact(c,struct.unpack('!H',m.exact(c,2))[0]);a=reply(q);c.sendall(struct.pack('!H',len(a))+a)
                    else:
                        q,a=s.recvfrom(4096);s.sendto(reply(q),a)
                t=threading.Thread(target=serve,daemon=True);t.start();self.assertEqual(m.query('127.0.0.1',port,'example.com',tcp),['1.2.3.4']);t.join(1)
if __name__=='__main__':unittest.main()
