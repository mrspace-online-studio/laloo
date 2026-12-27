set -x
mkdir -p _preview/ios; OUT=$PWD/_preview/ios; LOG=$OUT/log.txt; : > $LOG
cat > /tmp/srv.py <<'P'
import http.server,sys,urllib.parse
class H(http.server.SimpleHTTPRequestHandler):
    def do_GET(s):
        if s.path.startswith('/__log'):
            open(sys.argv[1],'a').write(urllib.parse.unquote(s.path[7:])+'\n'); s.send_response(204); s.end_headers(); return
        if s.path.startswith('/__lang'):
            b=b'''<!doctype html><meta name=viewport content="width=device-width"><h1 id=x>.</h1><script>
let o={c:location.search,ls:navigator.languages,l:navigator.language,dt:Intl.DateTimeFormat().resolvedOptions().locale,nf:new Intl.NumberFormat().resolvedOptions().locale,tz:Intl.DateTimeFormat().resolvedOptions().timeZone,ex:new Date(2026,11,26,18).toLocaleString(),
 loc:Object.getOwnPropertyNames(Intl.Locale.prototype).join(),nav:'preferredLocales' in navigator, ua:navigator.userAgent};
x.textContent=JSON.stringify(o);let s=document.createElement('script');s.src='/assets/laloo-units.js';s.onload=()=>{o.birim=window.lalooUnits.system();x.textContent=JSON.stringify(o);fetch('/__log?'+encodeURIComponent(JSON.stringify(o)))};document.head.append(s)</script>'''
            s.send_response(200); s.send_header('content-type','text/html'); s.end_headers(); s.wfile.write(b); return
        super().do_GET()
    def log_message(s,*a): pass
http.server.ThreadingHTTPServer(('127.0.0.1',8000),H).serve_forever()
P
python3 /tmp/srv.py $LOG & 
xcrun simctl list devices available | grep -i iphone | head -8
ID=$(xcrun simctl list devices available | grep -E 'iPhone 1[5-7]' | head -1 | grep -oE '[0-9A-F-]{36}')
xcrun simctl boot $ID; xcrun simctl bootstatus $ID -b
xcrun simctl status_bar $ID override --time 9:41 || true
xcrun simctl location $ID set 52.3731,4.8926
xcrun simctl privacy $ID grant location com.apple.mobilesafari || true
xcrun simctl openurl $ID http://localhost:8000/__lang?ilk; sleep 25
xcrun simctl io $ID screenshot --type=jpeg $OUT/0.jpg
xcrun simctl openurl $ID http://localhost:8000/
for i in 1 2 3 4 5 6; do sleep 2; xcrun simctl io $ID screenshot --type=jpeg $OUT/konum-$i.jpg; done
sleep 12; xcrun simctl io $ID screenshot --type=jpeg $OUT/konum-7.jpg
for c in "en-US en_US" "en-TR en_TR" "en-NL en_NL" "en-DE en_DE" "en-GB en_GB" "en-AU en_AU" "en-CA en_CA" "tr-TR tr_TR" "tr-US tr_US" "tr-US en_US" "de-DE de_DE" "de-US de_US" "es-US es_US" "es-MX es_MX" "en-US en_US@measure=metric" "en-US en_GB"; do
  set -- $c
  xcrun simctl terminate $ID com.apple.mobilesafari; 
  xcrun simctl spawn $ID defaults write -g AppleLanguages -array "$1"
  xcrun simctl spawn $ID defaults write -g AppleLocale -string "$2"
  sleep 1; xcrun simctl openurl $ID "http://localhost:8000/__lang?$1_$2"; sleep 6
done
sips -Z 1100 $OUT/*.jpg >/dev/null
cat $LOG
