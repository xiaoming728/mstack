const DEFAULT = "#D97757";
const PRESETS = { [DEFAULT]: "暖橙", "#E11D48": "玫红", "#7C3AED": "紫色", "#2563EB": "蓝色", "#0891B2": "青色", "#475569": "石墨" };
const $ = id => document.getElementById(id);

for (const [color, name] of Object.entries(PRESETS)) {
  const label = $("set").appendChild(document.createElement("label"));
  label.title = name;
  label.style.setProperty("--s", color);
  const input = label.appendChild(document.createElement("input"));
  Object.assign(input, { type: "radio", name: "preset", value: color, ariaLabel: name });
  label.append(document.createElement("i"));
}

function show(color) {
  const hex = color.toUpperCase();
  const [r, g, b] = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
  const style = document.documentElement.style;
  style.setProperty("--c", hex);
  style.setProperty("--t", (r * 299 + g * 587 + b * 114) / 1000 > 175 ? "#141413" : "#fff");
  for (const input of $("set").querySelectorAll("input")) input.checked = input.value === hex;
  $("own").value = hex.toLowerCase();
  $("hex").textContent = PRESETS[hex] ? `${PRESETS[hex]} ${hex}` : hex;
  $("reset").disabled = hex === DEFAULT;
}
async function save(color) {
  show(color);
  await chrome.storage.local.set({ color: color.toUpperCase() });
}

$("set").addEventListener("change", e => save(e.target.value));
$("own").addEventListener("input", e => show(e.target.value));
$("own").addEventListener("change", e => save(e.target.value));
$("reset").addEventListener("click", () => save(DEFAULT));
chrome.storage.local.get({ color: DEFAULT }).then(s => show(s.color));
