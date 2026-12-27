/* Laloo: distances in miles or kilometres.
   Order: what the visitor picked in the menu, then what the browser says about the phone (region of its language),
   then the country the phone is in (its time zone). The pages keep kilometres in their HTML, this script converts on the device. */
(() => {
  const KEY = "laloo_units";
  const REGION = { US:"us", PR:"us", GU:"us", VI:"us", AS:"us", MP:"us", UM:"us", LR:"us", GB:"uk", IM:"uk", JE:"uk", GG:"uk" };
  const US_ZONE = /^(America\/(New_York|Detroit|Kentucky\/.+|Indiana\/.+|Indianapolis|Louisville|Fort_Wayne|Chicago|Menominee|North_Dakota\/.+|Denver|Boise|Phoenix|Los_Angeles|Anchorage|Juneau|Sitka|Metlakatla|Yakutat|Nome|Adak|Puerto_Rico)|Pacific\/(Honolulu|Guam|Saipan|Pago_Pago)|US\/.+|Africa\/Monrovia)$/;
  const UK_ZONE = /^(Europe\/(London|Belfast|Jersey|Guernsey|Isle_of_Man)|GB(-Eire)?)$/;
  const read = () => { try{ return localStorage.getItem(KEY); }catch(e){ return null; } };
  const zone = () => { try{ return Intl.DateTimeFormat().resolvedOptions().timeZone || ""; }catch(e){ return ""; } };
  const byPlace = () => { const z = zone(); return US_ZONE.test(z) ? "us" : UK_ZONE.test(z) ? "uk" : "km"; };
  function byPhone(){
    const tag = (navigator.languages && navigator.languages[0]) || navigator.language || "";
    const set = /-u-(?:.*-)?ms-(metric|ussystem|uksystem)/i.exec(tag);
    if (set) return { metric:"km", ussystem:"us", uksystem:"uk" }[set[1].toLowerCase()];
    const region = /^[a-z]{2,3}(?:-[a-z]{4})?-([a-z]{2})\b/i.exec(tag);
    // iPhones outside Britain can also call plain English "en-GB", so that one counts only in Britain
    if (!region || (/^en-GB$/i.test(tag) && !UK_ZONE.test(zone()))) return null;
    return REGION[region[1].toUpperCase()] || "km";
  }
  const auto = () => byPhone() || byPlace();
  const miles = () => byPhone() === "uk" || (byPhone() !== "us" && byPlace() === "uk") ? "uk" : "us";   // who picks miles: yards in Britain, feet elsewhere
  const system = () => { const c = read(); return c === "km" ? "km" : c === "mi" ? miles() : auto(); };
  let sys = system();

  function num(v, digits, lang){
    try{ return new Intl.NumberFormat((lang || document.documentElement.lang || "en") + "-u-nu-latn", { maximumFractionDigits:digits }).format(v); }
    catch(e){ return String(+v.toFixed(digits)); }
  }
  // Metres in, [number, unit] out, rounded the way people read it
  function parts(m, lang, s = sys){
    if (s === "km") return m < 995 ? [num(Math.max(10, Math.round(m/10)*10), 0, lang), "m"] : [num(m/1000, m < 9950 ? 1 : 0, lang), "km"];
    const mi = m / 1609.344, small = s === "us" ? m / .3048 : m / .9144;
    if (s === "us" && small < 1000) return [num(small < 200 ? Math.max(10, Math.round(small/10)*10) : Math.round(small/50)*50, 0, lang), "ft"];
    if (s === "uk" && small < 440) return [num(Math.max(10, Math.round(small/10)*10), 0, lang), "yd"];
    return [num(Math.max(.1, mi), mi < 9.95 ? 1 : 0, lang), "mi"];
  }
  const text = (m, lang) => parts(m, lang).join(" ");
  window.lalooUnits = { text, parts, system:() => sys, set(v){ try{ localStorage.setItem(KEY, v); }catch(e){} sys = system(); } };

  // ---- Prebuilt pages ----
  if (document.documentElement.hasAttribute("data-own-units")) return;      // the home page draws its own
  const METRIC = /(^|[^\d.,–-])(\d+(?:[.,]\d+)?)([ \u00a0]|-(?=kilo))(km|kilomet(?:er|re)s?|met(?:er|re)s?|m)\b(?!\/|\s*per\b|\s*tall\b|\s*high\b|\s*\([^)]*mi)(['’]\p{L}+)?/gu;
  const MILES = /(^|[^\d.,–-])(\d+(?:[.,]\d+)?)([ \u00a0-])(miles?|mi)\b(?!\/|\s*per\b|\s*\([^)]*k?m)/g;
  const value = s => /^\d{1,3}[.,]\d{3}$/.test(s) && s[1] !== "." ? +s.replace(/[.,]/, "") : +s.replace(",", ".");
  const metres = (n, unit) => value(n) * (/^k/.test(unit) ? 1000 : 1);
  function convert(t, live){
    if (sys === "km" && !live) return t.replace(MILES, (all, a, n, gap, u) => `${all} (${text(value(n)*1609.344)})`);
    const label = t.includes(" · ") || /^\D{0,4}[\d.,]+\s?k?m\s*(left)?$/.test(t.trim());
    const given = i => /\bmi(les?|llas)?\s*\($/.test(t.slice(0, i));      // "2.5 miles (4 km)" already says both
    return t.replace(METRIC, (all, a, n, gap, u, tail, i) => given(i + a.length) ? all : label ? a + text(metres(n, u)) + (tail || "") : `${all} (${text(metres(n, u))})`);
  }
  function run(root, live){
    const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode:n => n.parentElement && n.parentElement.closest("script,style,noscript,textarea") ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT });
    const nodes = []; while (walk.nextNode()) nodes.push(walk.currentNode);
    nodes.forEach(n => {
      // "<b>1.6</b> km": the number and the unit sit in two places
      const split = sys !== "km" && /^\s*(km|m)\b(?! ·)/.exec(n.data), b = split && n.previousSibling;
      if (b && b.nodeType === 1 && /^[\d.,]+$/.test(b.textContent.trim())){
        const p = parts(metres(b.textContent.trim(), split[1])); b.textContent = p[0]; n.data = n.data.replace(split[1], p[1]); return;
      }
      const t = convert(n.data, live); if (t !== n.data) n.data = t;
    });
  }
  function start(){
    run(document.body);
    // The 3D walk writes how much is left while it moves
    const hud = document.getElementById("hudt");
    if (hud) new MutationObserver((_, o) => { o.disconnect(); run(hud, true); o.observe(hud, { childList:true }); }).observe(hud, { childList:true });
  }
  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", start) : start();
})();
