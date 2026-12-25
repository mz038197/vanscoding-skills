// 把每一區排進一張 A3，再檢查全部的字和圖。
// 結果寫在 <html data-fits>：yes 或 no。<html data-tight> 是放不下的那幾區。
(() => {
  const main = document.querySelector("main");
  const find = (selector) => main.querySelector(selector);
  const data = JSON.parse(document.querySelector("#data").textContent);
  const { textLines, overlaps, isInside, markWords, shrink } = Diagram;
  const [header, why, architecture, flow, screens, footer] =
    [".header", ".why", ".architecture", ".flow", ".screens", ".footer"].map(find);
  const HEIGHT = 4961;
  // 內容最多時，每一區最多可以這麼高。加起來剛好一張。
  const MOST = new Map([[header, 560], [why, 470], [footer, 590]]);
  const MARGIN = 6;
  const tight = new Set();
  const problems = [];
  const between = (low, high, size) => low + (high - low) * Math.max(0, Math.min(1, size));

  for (const element of main.querySelectorAll("h1 span, .zh")) {
    if (!element.children.length) element.textContent = markWords(element.textContent);
  }

  // 中間的兩張圖

  function setUp(section, draw, content) {
    const host = section.querySelector(".diagram");
    return host && content ? draw(host, content) : null;
  }
  if (data.architecture) Diagram.key(architecture.querySelector("h2"), data.architecture);
  const drawings = new Map([
    [architecture, setUp(architecture, Diagram.architecture, data.architecture)],
    [flow, setUp(flow, Diagram.flow, data.flow)],
  ]);
  const FULL_WIDTH = 3148;
  const LARGEST_DIAGRAM = 1180;

  function diagramHeight(section, size) {
    const drawing = drawings.get(section);
    if (!drawing) return 200;
    const smallest = drawing.heightAt(FULL_WIDTH, 0);
    return Math.max(smallest, Math.min(drawing.heightAt(FULL_WIDTH, size), LARGEST_DIAGRAM));
  }

  // 標題和邊緣的高度，不算圖。
  function frameHeight(section) {
    const content = section.querySelector(".diagram, .pair, .empty");
    content.style.height = "0px";
    return section.offsetHeight;
  }

  // 作品名稱：先試一行，再試兩行。
  function setTitle(size) {
    const title = find("h1");
    const text = title.firstElementChild;
    const width = title.offsetWidth;
    text.style.width = "fit-content";
    const twoLines = between(150, 216, size);
    const works = (font) => {
      title.style.fontSize = `${font}px`;
      const lines = Math.round(text.offsetHeight / (font * 1.16));
      return text.offsetWidth <= width && lines <= (font > twoLines ? 1 : 2);
    };
    const font = shrink(Math.round(between(260, 340, size)), 140, works);
    if (!works(font)) tight.add("作品名稱");
  }

  // 實際畫面：圖的下面或旁邊放說明，選圖比較大的那一種。

  const UNDER = 60; // 圖和下面的說明中間，要放得下角落的圓點。

  // 圓點全部放在圖的外面，才不會蓋住圖裡的字。DOT 是圓點加外框的半徑。
  const DOT = 61;
  const ABOVE = 100; // 圓點在圖的正上方時，圖要往下移這麼多。
  const BELOW = 75; // 圓點在圖的正下方時，說明要再往下移這麼多。
  const INNER = 65; // 圓點在兩張圖中間時，圖要讓出的寬度。

  // 每個圓點在圖的哪一邊，和從上到下的比例。
  // 「中」放在旁邊的中間高度，在另一個圓點的對面。
  function dotSides(shot) {
    const dots = [...shot.querySelectorAll(".number")];
    return dots.map((dot) => {
      const place = dot.dataset.place;
      const down = place.includes("上") ? 0 : place.includes("下") ? 1 : 0.5;
      if (place === "上" || place === "下") return { dot, side: place, down };
      if (place !== "中") return { dot, side: place[0], down };
      const isLeftTaken = dots.some((other) => other.dataset.place.includes("左"));
      return { dot, side: isLeftTaken ? "右" : "左", down };
    });
  }

  function layScreen(screen, height) {
    const shot = screen.querySelector(".shot");
    const captions = screen.querySelector(".captions");
    if (!shot) return;
    const dots = dotSides(shot);
    const has = (side) => dots.some((item) => item.side === side);
    const isFirst = !screen.previousElementSibling;
    const above = has("上") ? ABOVE : 0;
    const under = UNDER + (has("下") ? BELOW : 0);
    const width = screen.offsetWidth;
    const start = !isFirst && has("左") ? INNER : 0;
    const end = isFirst && has("右") ? INNER : 0;
    const beside = has("右") ? 2 * DOT + 28 : 50;
    const ratio = Number(shot.dataset.ratio);
    captions.className = "captions";
    captions.style.width = `${width}px`;
    const count = captions.children.length;
    captions.style.gridTemplateColumns = count > 1 ? "1fr 1fr" : "1fr";
    const below = height - captions.offsetHeight - under - above;
    const belowHeight = Math.max(10, Math.min(below, (width - start - end) / ratio));
    const NARROWEST = 760;
    const besideHeight = Math.min(height - Math.max(UNDER, above) - under, (width - start - NARROWEST - beside) / ratio);
    const isBeside = besideHeight ** 2 > belowHeight ** 2 * 1.2;
    const shotHeight = isBeside ? besideHeight : belowHeight;
    const shotWidth = shotHeight * ratio;
    const used = shotWidth + beside;
    Object.assign(shot.style, { width: `${shotWidth}px`, height: `${shotHeight}px` });
    if (isBeside) {
      captions.className = "captions beside";
      const captionWidth = Math.min(width - start - used, 900);
      const left = start + (width - start - used - captionWidth) / 2;
      captions.style.gridTemplateColumns = "1fr";
      captions.style.width = `${captionWidth}px`;
      Object.assign(shot.style, { left: `${left}px`, top: `${Math.max(above, (height - shotHeight) / 2)}px` });
      Object.assign(captions.style, { left: `${left + used}px`, top: "0", height: `${height}px` });
    } else {
      const left = start + (width - start - end - shotWidth) / 2;
      const top = above + Math.max(0, (height - above - shotHeight - under - captions.offsetHeight) / 2);
      Object.assign(shot.style, { left: `${left}px`, top: `${top}px` });
      Object.assign(captions.style, { left: "0", top: `${top + shotHeight + under}px`, height: "auto" });
    }
    const inset = 47; // 角落的圓點只比圖高一點，不會碰到上面的標題。
    for (const item of dots) {
      item.x = { 左: -DOT, 右: shotWidth + DOT }[item.side] ?? shotWidth / 2;
      item.y = inset + (shotHeight - 2 * inset) * item.down;
      if (item.side === "上") item.y = -DOT;
      if (item.side === "下") item.y = shotHeight + DOT;
    }
    // 圖很扁時，同一邊的兩個圓點要分開。
    const [upper, lower] = [...dots].sort((one, other) => one.y - other.y);
    if (lower && upper.side === lower.side) {
      const apart = 2 * DOT + 6;
      upper.y = Math.max(inset, Math.min(upper.y, lower.y - apart));
      lower.y = Math.max(lower.y, upper.y + apart);
    }
    for (const { dot, x, y } of dots) {
      Object.assign(dot.style, { left: `${x - 46}px`, top: `${y - 46}px` });
    }
  }

  // 圖片用滿欄寬時要多高，加上說明。
  function wantedScreens() {
    const heights = [...main.querySelectorAll(".screen")].map((screen) => {
      const shot = screen.querySelector(".shot");
      if (!shot) return 400;
      const sides = dotSides(shot).map((item) => item.side);
      const dots = (sides.includes("上") ? ABOVE : 0) + (sides.includes("下") ? BELOW : 0);
      return Math.min(900, screen.offsetWidth / Number(shot.dataset.ratio)) + 210 + dots;
    });
    return Math.max(...heights);
  }
  const FEWEST_SCREENS = Math.min(500, wantedScreens());

  // 測試結果的大數字，最多佔這一欄的四成。
  for (const number of footer.querySelectorAll(".score strong")) {
    shrink(220, 110, (font) => {
      number.style.fontSize = `${font}px`;
      return number.offsetWidth <= number.parentElement.offsetWidth * 0.42;
    });
  }

  function arrange(size) {
    main.style.setProperty("--t", Math.max(0, Math.min(1, size)));
    setTitle(size);
    const fixed = [header, why, footer].map((section) => section.offsetHeight);
    const frames = [architecture, flow, screens].map(frameHeight);
    const diagrams = [architecture, flow].map((section) => diagramHeight(section, size));
    const gap = between(20, 48, size);
    const all = [...fixed, ...frames, ...diagrams, gap * 5];
    const rest = HEIGHT - all.reduce((total, height) => total + height, 0);
    const wanted = wantedScreens();
    return { rest, wanted, gap, frames, diagrams, works: rest >= between(FEWEST_SCREENS, wanted, size) };
  }

  // 由大到小，找第一個全部放得下的大小。
  let result;
  for (let size = 1.4; size > -0.01; size -= 0.05) {
    tight.clear();
    result = arrange(Math.max(0, size));
    if (result.works) break;
  }
  let { rest, wanted, gap, frames, diagrams } = result;
  if (rest < FEWEST_SCREENS) {
    for (const [section, most] of MOST) if (section.offsetHeight > most) tight.add(section.dataset.name);
    problems.push(`少 ${Math.round(FEWEST_SCREENS - rest)}px`);
    if (!tight.size) tight.add("全部");
    rest = Math.max(rest, 300);
  }
  // 還有空間時，圖和間隔都變大一點，不留一大塊空白。
  const extra = Math.max(0, rest - wanted);
  const screenHeight = rest - extra;
  diagrams = diagrams.map((height, index) => (drawings.get([architecture, flow][index]) ? height + Math.min(extra * 0.35, 260) : height));
  const left = HEIGHT - [header, why, footer].reduce((total, section) => total + section.offsetHeight, 0)
    - frames.reduce((total, height) => total + height, 0) - diagrams[0] - diagrams[1] - screenHeight;
  gap = left / 5;

  let top = header.offsetHeight + gap;
  why.style.top = `${top}px`;
  top += why.offsetHeight + gap;
  [architecture, flow].forEach((section, index) => {
    section.style.top = `${top}px`;
    section.style.height = `${frames[index] + diagrams[index]}px`;
    if (drawings.get(section) && !drawings.get(section).draw(FULL_WIDTH, diagrams[index])) {
      tight.add(section.dataset.name);
    }
    top += frames[index] + diagrams[index] + gap;
  });
  screens.style.top = `${top}px`;
  screens.querySelector(".pair").style.height = `${screenHeight}px`;
  for (const screen of main.querySelectorAll(".screen")) layScreen(screen, screenHeight);

  // 最下面：內容少的那一欄，字大一點。
  const inner = footer.clientHeight - 2 * parseFloat(getComputedStyle(footer).paddingTop);
  for (const rows of footer.querySelectorAll(".rows")) {
    const column = rows.parentElement;
    shrink(84, 60, (font) => {
      rows.style.setProperty("--rows", `${font}px`);
      const bottom = column.lastElementChild.getBoundingClientRect().bottom - column.getBoundingClientRect().top;
      return bottom <= inner + 1 && rows.scrollWidth <= column.clientWidth;
    });
  }

  // 最後的檢查：字都在自己的那一區裡，也沒有疊在一起或太小。
  const lines = textLines(main);
  const nameOf = (line) => line.element.closest("[data-name]").dataset.name;
  for (const line of lines) {
    const box = line.element.closest("[data-column], [data-name]");
    const outer = box.getBoundingClientRect();
    const area = { left: outer.left, right: outer.right, top: outer.top, bottom: Math.min(outer.bottom, HEIGHT) };
    // 圖外面的圓點可以用到頁邊的空白。
    if (line.element.closest(".shot")) Object.assign(area, { left: outer.left - 2 * DOT, right: outer.right + 2 * DOT });
    if (box.dataset.column !== undefined) area.bottom = footer.contains(box) ? HEIGHT - 20 : area.bottom + 2;
    if (!isInside(line, area, MARGIN) || line.size < 50) {
      tight.add(nameOf(line));
      problems.push(`超出：${line.node.data}`);
    }
  }
  for (const [one, other] of overlaps(lines)) {
    tight.add(nameOf(one)).add(nameOf(other));
    problems.push(`重疊：${one.node.data}／${other.node.data}`);
  }
  const root = document.documentElement;
  // 給寫程式的人看的，學生的訊息用 data-tight。
  main.dataset.problem = problems.join("；");
  root.dataset.tight = [...tight].join(" ");
  root.dataset.fits = tight.size ? "no" : "yes";
})();
