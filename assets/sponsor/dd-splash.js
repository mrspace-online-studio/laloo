// Damn Denim geçiş ekranı (şehir, rota ve hikaye sayfaları): site içi bir linke tıklayınca 1,5 sn gösterilir, dokununca geçer.
(function(){
  if(window.__ddSplash)return;window.__ddSplash=1;
  var css=".dd-go{position:fixed;inset:0;z-index:5000;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;padding:24px 28px;text-align:center;color:#F4EEE2;background:#16233a;cursor:pointer;overflow:hidden;animation:dd-go-in .25s ease both}"+
    ".dd-go::before{content:'';position:absolute;inset:0;background:url(/assets/sponsor/damn-denim-fabric.webp) center/cover no-repeat;opacity:.9}"+
    ".dd-go::after{content:'';position:absolute;inset:0;background:radial-gradient(ellipse at 50% 42%,rgba(22,35,58,.05),rgba(10,16,28,.6) 82%)}"+
    ".dd-go>*{position:relative;z-index:1;margin:0}"+
    ".dd-go small{font:600 12px/1.3 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;letter-spacing:.14em;text-transform:uppercase;opacity:.9;white-space:nowrap}"+
    ".dd-go .dd-w{display:grid;place-items:center}"+
    ".dd-go .dd-aura{position:absolute;z-index:0;left:50%;top:50%;width:118%;aspect-ratio:1;border-radius:50%;transform:translate(-50%,-50%);background:conic-gradient(from 0deg,#ff3d6e,#ff9f1c,#ffe14d,#3ddc84,#2ec5ff,#7b61ff,#ff3dd2,#ff3d6e);filter:blur(28px);opacity:.6;animation:dd-aura 4.8s linear infinite}"+
    ".dd-go img{position:relative;z-index:1;width:min(64vw,290px);height:auto;filter:drop-shadow(0 0 16px rgba(255,170,110,.55))}"+
    ".dd-go em{display:block;max-width:340px;font-style:normal;text-transform:uppercase;letter-spacing:.02em;font:800 clamp(21px,6vw,30px)/1.15 Georgia,'Times New Roman',serif}"+
    ".dd-go .dd-cal{font-style:italic;color:#F2C14E;background:linear-gradient(180deg,#FFE7A3 0%,#F2C14E 55%,#D99A2B 100%);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;padding-right:.1em}"+
    ".dd-go b{text-transform:uppercase;letter-spacing:.03em;white-space:nowrap;padding:8px 14px;border-radius:999px;background:#D64A28;color:#fff;font:700 12px/1 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif}"+
    "@keyframes dd-aura{0%{transform:translate(-50%,-50%) rotate(0) scale(.92);opacity:.5}25%{transform:translate(-50%,-50%) rotate(90deg) scale(1.06);opacity:.8}50%{transform:translate(-50%,-50%) rotate(180deg) scale(.92);opacity:.5}75%{transform:translate(-50%,-50%) rotate(270deg) scale(1.06);opacity:.8}100%{transform:translate(-50%,-50%) rotate(360deg) scale(.92);opacity:.5}}"+
    "@keyframes dd-go-in{from{opacity:0}to{opacity:1}}@media (prefers-reduced-motion:reduce){.dd-go,.dd-go .dd-aura{animation:none}}";
  function show(go){
    if(!document.getElementById("dd-go-css")){var st=document.createElement("style");st.id="dd-go-css";st.textContent=css;document.head.appendChild(st);}
    var s=document.createElement("div");s.className="dd-go";s.setAttribute("aria-hidden","true");
    s.innerHTML='<small>Laloo is presented by</small><span class="dd-w"><span class="dd-aura"></span><img src="/assets/sponsor/damn-denim-logo.webp" alt="" width="360" height="234"></span><p><em>The <span class="dd-cal">California</span> jeans house, shipping worldwide</em></p><b>Shop at damndenim.us</b>';
    document.body.appendChild(s);
    var gone=false,t=setTimeout(done,1500);
    function done(){if(gone)return;gone=true;clearTimeout(t);location.href=go;}
    s.addEventListener("click",done);
  }
  addEventListener("pageshow",function(e){if(e.persisted){var o=document.querySelector(".dd-go");if(o)o.remove();}});
  document.addEventListener("click",function(e){
    if(e.defaultPrevented||e.button!==0||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return;
    var a=e.target.closest&&e.target.closest("a[href]");
    if(!a||(a.target&&a.target!=="_self")||a.hasAttribute("download"))return;
    var u;try{u=new URL(a.getAttribute("href"),location.href);}catch(x){return;}
    if(u.origin!==location.origin||(u.pathname===location.pathname&&u.search===location.search))return;
    if(/\.(png|jpe?g|webp|svg|pdf|json|txt|xml)$/i.test(u.pathname))return;
    e.preventDefault();show(u.href);
  },true);
})();
