// Rota haritalarının kaynak yazısı: telefonda önce açık durur, 6 saniye sonra köşedeki "i"ye toplanır.
// OpenStreetMap kuralı: yazı en az 5 saniye görünür, sonra bir düğmeden yine açılabilir. tools/theme.py ekler.
(function(){
  if (!matchMedia("(max-width: 899px)").matches) return;
  var tries = 0, wait = setInterval(function(){
    var el = document.querySelector(".maplibregl-ctrl-attrib.maplibregl-compact-show");
    if (++tries > 240) clearInterval(wait);
    if (!el || !el.textContent.trim()) return;
    clearInterval(wait);
    setTimeout(function(){ el.classList.remove("maplibregl-compact-show"); el.removeAttribute("open"); }, 6000);
  }, 250);
})();
