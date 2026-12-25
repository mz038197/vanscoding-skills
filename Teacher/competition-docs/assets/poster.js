// 決定文字的大小，讓全部的內容剛好放進一張 A3。
// 結果寫在 <html data-fits>：yes 是放得下，no 是縮到最小還是放不下。
(() => {
  const main = document.querySelector("main");
  const find = (selector) => main.querySelector(selector);
  const [title, stage, shot] = ["h1", ".stage", ".shot"].map(find);
  const [field, circle, problem] = [".field", ".circle", ".problem"].map(find);
  const wide = main.classList.contains("wide");
  const ratio = Number(main.dataset.ratio);
  const HEIGHT = 4961;
  const LARGEST = 1.3;
  const SMALLEST = 0.8; // 最小的英文是 50px，也就是 12pt。
  // 主畫面至少要有這麼高，評審才看得清楚。文字很多時才用比較小的。
  const minimumHeight = (scale) =>
    scale >= 1 ? (wide ? 1550 : 2050) : wide ? 1080 : 1750;
  const MAX_HEIGHT = wide ? 1900 : 2300;
  const MAX_WIDTH = wide ? 3080 : 1420;

  function markWords() {
    const segmenter = new Intl.Segmenter("zh-Hant", { granularity: "word" });
    for (const element of main.querySelectorAll("h1 span, .zh")) {
      let text = "";
      for (const { segment, isWordLike } of segmenter.segment(element.textContent)) {
        // 標點不能在一行的開頭，左括號不能在一行的最後。
        text += isWordLike && text && !/[「『（《〈【(\[]$/.test(text) ? `\u200b${segment}` : segment;
      }
      element.textContent = text;
    }
  }

  // 回傳作品名稱是不是在 3 行以內。
  function setTitle(scale) {
    for (let size = Math.round(56 * Math.min(1, scale)) * 10; size >= 180; size -= 10) {
      title.style.fontSize = `${size}px`;
      const lines = Math.round(title.firstElementChild.offsetHeight / (size * 1.16));
      if (lines <= (size >= 260 ? 1 : 2)) return true;
      if (size === 180) return lines <= 3;
    }
  }

  // 分成兩行的文字，盡量在標點後面換行。
  function breakAfterPunctuation() {
    for (const element of main.querySelectorAll("h1 span, .zh")) {
      const text = element.textContent;
      const height = element.offsetHeight;
      const line = parseFloat(getComputedStyle(element).lineHeight);
      if (Math.round(height / line) !== 2) continue;
      const places = [...text.matchAll(/[，。：；！？](?=.)/g)]
        .map((match) => match.index + 1)
        .sort((a, b) => Math.abs(a - text.length / 2) - Math.abs(b - text.length / 2));
      for (const place of places) {
        const rest = text.slice(place).replace(/^\u200b/, "");
        element.replaceChildren(text.slice(0, place), document.createElement("br"), rest);
        if (element.offsetHeight <= height) break;
        element.textContent = text;
      }
    }
  }

  function layOut(scale) {
    const titleFits = setTitle(scale);
    main.style.setProperty("--s", scale);
    // 先讓文字決定高度，再看主畫面可以多大。
    shot.style.width = shot.style.height = "0";
    if (!wide) stage.style.width = `${Math.min(MAX_WIDTH, MAX_HEIGHT * ratio)}px`;
    const largest = Math.min(MAX_HEIGHT, MAX_WIDTH / ratio);
    const height = Math.min(stage.offsetHeight, largest);
    shot.style.width = `${height * ratio}px`;
    shot.style.height = `${height}px`;
    return titleFits && main.scrollHeight <= HEIGHT && height >= Math.min(minimumHeight(scale), largest);
  }

  markWords();
  let scale = LARGEST;
  let fits = layOut(scale);
  while (!fits && scale > SMALLEST) {
    scale = Math.max(SMALLEST, scale - 0.02);
    fits = layOut(scale);
  }

  breakAfterPunctuation();

  const box = shot.getBoundingClientRect();
  const bottom = wide
    ? box.top + box.height * 0.6
    : problem.getBoundingClientRect().bottom - 120;
  field.style.height = `${bottom}px`;
  const radius = wide ? 420 : Math.min(box.width / 2 + 110, 860);
  const x = wide ? 3508 - 330 : box.left + box.width / 2;
  const y = wide ? box.top + 60 : box.top + box.height * 0.42;
  Object.assign(circle.style, {
    width: `${radius * 2}px`,
    height: `${radius * 2}px`,
    left: `${x - radius}px`,
    top: `${y - radius}px`,
  });
  document.documentElement.dataset.fits = fits ? "yes" : "no";
})();
