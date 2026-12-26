// browser-harness 会在自己控制的标签标题前加 "🐴任务名 "，这里只认这个前缀。
const MARK = /^🐴([^\s📌✋]*)[📌✋]?\s/u;
const seenKey = tabId => `seen${tabId}`;
const markSeen = tabId => chrome.storage.session.set({ [seenKey(tabId)]: true });

async function group(tabId) {
  const tab = await chrome.tabs.get(tabId);
  const mark = tab.title?.match(MARK);
  if (!mark || tab.pinned) return;
  const title = `🐴 ${mark[1] || "AI"}`;
  if (tab.groupId === -1) {
    // 用户看过的标签是用户自己的，AI 只是借用，不挪动
    const key = seenKey(tabId);
    if ((await chrome.storage.session.get(key))[key]) return;
  } else {
    const current = await chrome.tabGroups.get(tab.groupId);
    if (!current.title?.startsWith("🐴") || current.title === title) return;
  }
  const same = (await chrome.tabGroups.query({ windowId: tab.windowId })).find(g => g.title === title);
  if (same) return void (await chrome.tabs.group({ tabIds: tabId, groupId: same.id }));
  const groupId = await chrome.tabs.group({ tabIds: tabId, createProperties: { windowId: tab.windowId } });
  await chrome.tabGroups.update(groupId, { title, color: "blue" });
}

// 逐个处理，否则两个标签同时到会建出两个同名组
let queue = Promise.resolve();
chrome.tabs.onUpdated.addListener((tabId, change) => {
  if (change.title && MARK.test(change.title)) queue = queue.then(() => group(tabId)).catch(e => console.warn(e.message));
});
chrome.tabs.onActivated.addListener(({ tabId }) => markSeen(tabId));

const keepExisting = async () => {
  for (const tab of await chrome.tabs.query({})) if (!MARK.test(tab.title ?? "")) await markSeen(tab.id);
};
chrome.runtime.onInstalled.addListener(keepExisting);
chrome.runtime.onStartup.addListener(keepExisting);

// browser-harness 只在后台脚本醒着时读得到颜色，换颜色时要叫醒它
chrome.storage.local.onChanged.addListener(() => {});
