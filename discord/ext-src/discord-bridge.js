// (3.9.6) discord.com: unsichtbaren Erweiterungs-Rahmen einhängen (Rechenwerk, Speicher, Downloads für Tropfen in der Seite).
(() => {
  if (document.getElementById("tropfen-engine")) return;
  const f = document.createElement("iframe");
  f.id = "tropfen-engine";
  f.src = chrome.runtime.getURL("engine.html");
  f.tabIndex = -1; f.setAttribute("aria-hidden", "true"); f.title = "Tropfen";
  f.style.cssText = "position:fixed;left:-20px;top:-20px;width:1px;height:1px;border:0;opacity:0;pointer-events:none";
  (document.body || document.documentElement).append(f);
})();
