# 로컬 시험 서버(8781). 진짜 Supabase·CDN·구글에 연결하지 않는다
import http.server,os,re,json,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
P="/private/tmp/claude-501/-Users-ichan-yeong-Desktop-----/7f1af81c-6f37-4a6d-a264-2775854e91c8/scratchpad/lit/honbap/06_앱/public/discover/"
H=os.path.dirname(os.path.abspath(__file__))
def muts():
    f=H+"/muts.json"; return json.load(open(f)) if os.path.exists(f) else []
def page(i):
    s=open(P+"index.html",encoding="utf-8").read()
    if i is not None:
        o,n=muts()[i]; assert s.count(o)==1,(i,s.count(o)); s=s.replace(o,n)
    s=s.replace("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.45.4/dist/umd/supabase.js","/fake.js")
    s=s.replace("s.integrity=sri;s.crossOrigin='anonymous'","0")
    s=re.sub(r"https?://(?!www\.w3\.org)[^\s'\"`)<]+","/blocked",s)
    return s.encode()
class R(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        u=self.path.split("?")[0]; t="text/html; charset=utf-8"
        try:
            if u=="/discover/": b=page(None)
            elif u.startswith("/m/"): b=page(int(u.split("/")[2]))
            elif u=="/config.js": t="text/javascript"; b=b"window.HONBAP_CFG={supabaseUrl:location.origin+'/fake',supabaseKey:'k',googleClientId:'g'};"
            elif u=="/fake.js": t="text/javascript"; b=open(H+"/fake.js","rb").read()
            elif u=="/": b=open(H+"/run.html","rb").read()
            elif u=="/muts": b=str(len(muts())).encode()
            elif u.startswith("/discover/"): t="text/javascript" if u.endswith("js") else t; b=open(P+os.path.basename(u),"rb").read()
            else: raise FileNotFoundError
            self.send_response(200)
        except FileNotFoundError: b=b""; self.send_response(404)
        except Exception as e: b=repr(e).encode(); self.send_response(500)
        self.send_header("Content-Type",t); self.send_header("Cache-Control","no-store"); self.end_headers(); self.wfile.write(b)
    def do_POST(self): self.send_response(404); self.end_headers()
    def log_message(self,*a): pass
http.server.ThreadingHTTPServer(("127.0.0.1",8781),R).serve_forever()
