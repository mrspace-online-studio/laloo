// Damn Denim geçiş ekranı (şehir, rota ve hikaye sayfaları): site içi bir linke tıklayınca 1,5 sn gösterilir, dokununca geçer.
(function(){
  if(window.__ddSplash)return;window.__ddSplash=1;
  var css=".dd-go{position:fixed;inset:0;z-index:5000;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:20px;padding:24px 28px;text-align:center;color:#F4EEE2;background:#16233a;cursor:pointer;animation:dd-go-in .25s ease both}"+
    ".dd-go::before{content:'';position:absolute;inset:0;background:url(/assets/sponsor/damn-denim-fabric.webp) center/cover no-repeat;opacity:.9}"+
    ".dd-go::after{content:'';position:absolute;inset:0;background:radial-gradient(ellipse at 50% 42%,rgba(22,35,58,.05),rgba(10,16,28,.6) 82%)}"+
    ".dd-go>*{position:relative;z-index:1;margin:0}"+
    ".dd-go img{width:min(64vw,290px);height:auto;filter:drop-shadow(0 0 16px rgba(255,170,110,.55))}"+
    ".dd-go small{display:block;margin-bottom:10px;font:600 12px/1.3 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;letter-spacing:.14em;text-transform:uppercase;opacity:.9}"+
    ".dd-go em{display:block;max-width:340px;font-style:normal;text-transform:uppercase;letter-spacing:.02em;font:800 clamp(21px,6vw,30px)/1.15 Georgia,'Times New Roman',serif}"+
    ".dd-go b{text-transform:uppercase;letter-spacing:.03em;white-space:nowrap;padding:8px 14px;border-radius:999px;background:#D64A28;color:#fff;font:700 12px/1 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif}"+
    "@font-face{font-family:'DD Script';src:url(/assets/sponsor/fonts/great-vibes-california.woff2) format('woff2');font-display:swap}"+
    "@font-face{font-family:'DD Slab';src:url(/assets/sponsor/fonts/arvo-denim.woff2) format('woff2');font-weight:700;font-display:swap}"+
    ".dd-cal{display:inline-block;font-family:'DD Script','Snell Roundhand','Segoe Script',cursive;font-weight:400;text-transform:none;letter-spacing:0;font-size:1.5em;line-height:.9;padding:0 .12em .05em;background:linear-gradient(180deg,#fff3c4 0%,#f0cc66 40%,#c4912f 75%,#f3d684 100%);-webkit-background-clip:text;background-clip:text;color:transparent;filter:drop-shadow(0 1px 1px rgba(0,0,0,.45))}"+
    ".dd-dn{display:inline-block;font-family:'DD Slab',Rockwell,Georgia,serif;font-weight:700;text-transform:uppercase;letter-spacing:.02em;color:#F4EEE2;line-height:1.05;padding:0 .12em;border-top:1.5px dashed #D64A28;border-bottom:1.5px dashed #D64A28;text-shadow:0 0 8px rgba(255,170,110,.55)}"+
    "@keyframes dd-go-in{from{opacity:0}to{opacity:1}}@media (prefers-reduced-motion:reduce){.dd-go{animation:none}}";
  function show(go){
    if(!document.getElementById("dd-go-css")){var st=document.createElement("style");st.id="dd-go-css";st.textContent=css;document.head.appendChild(st);}
    var s=document.createElement("div");s.className="dd-go";s.setAttribute("aria-hidden","true");
    s.innerHTML='<img src="/assets/sponsor/damn-denim-logo.webp" alt="" width="360" height="234"><p><small>Presented by <span class="dd-dn">Damn Denim</span>,</small><em>the <span class="dd-cal">California</span> jeans house going worldwide</em></p><b>We ship jeans worldwide \u00b7 damndenim.us</b>';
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
