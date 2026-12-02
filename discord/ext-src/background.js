// Kontextmenü: markierten Text mit Tropfen ver-/entschlüsseln (öffnet das Panel in der Seite)
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({ id: "tropfen", title: "Mit Tropfen ver-/entschlüsseln", contexts: ["selection", "editable"] });
});
chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId !== "tropfen" || !tab || tab.id == null) return;
  try { await chrome.tabs.sendMessage(tab.id, { tropfen: "open", text: info.selectionText || "" }); }
  catch { try { await chrome.storage.session.set({ tropfenText: info.selectionText || "" }); await chrome.action.openPopup(); } catch {} }
});
