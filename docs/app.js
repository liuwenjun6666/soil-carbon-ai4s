(function () {
  "use strict";

  const data = window.STUDY_DATA;
  const themeLabels = {
    pore: "孔隙与微生境",
    cue: "微生物碳利用效率",
    fixation: "CO₂ 固定与微生物源碳",
    stabilization: "有机碳稳定化"
  };
  const evidenceLabels = {
    review_theory: "综述/理论",
    experiment: "实验/观测",
    model_synthesis: "模型/定量综合"
  };

  if (!data || !Array.isArray(data.papers)) {
    const lab = document.getElementById("lab-content");
    if (lab) lab.textContent = "项目数据未加载，请先运行 scripts/analyze.py。";
    return;
  }

  const examples = {
    pore: {
      source: "When pore connectivity increases, substrate access may increase, but this association does not by itself demonstrate causality.",
      translation: "孔隙连通性提高时，底物的可及性可能增强；但这一关联本身并不能证明因果关系。",
      notes: [
        ["pore connectivity", "孔隙连通性"],
        ["may increase", "可能增强；未删去情态"],
        ["association", "关联；未升级为因果关系"]
      ]
    },
    cue: {
      source: "Microbial carbon-use efficiency was positively associated with SOC storage across the sampled soils.",
      translation: "在所采土壤中，微生物碳利用效率与土壤有机碳储量呈正相关。",
      notes: [
        ["carbon-use efficiency", "微生物碳利用效率，不译“碳固定”"],
        ["SOC storage", "需按原文口径译储量/储存"],
        ["associated with", "相关；不写“促进”或“驱动”"],
        ["warn:证据边界", "相关结果不能在译文中自动变成因果结论"]
      ]
    },
    fixation: {
      source: "Autotrophic CO2 fixation may contribute to SOC formation, but its long-term effect on carbon sequestration depends on stabilization.",
      translation: "自养 CO₂ 固定可能促进土壤有机碳形成，但其对碳固存的长期作用取决于稳定化过程。",
      notes: [
        ["CO2 fixation", "CO₂ 固定：微生物转化过程"],
        ["carbon sequestration", "碳固存：长期储存过程"],
        ["stabilization", "稳定化：过程，不是稳定性的泛称"],
        ["may contribute", "可能促进；保留推测强度"]
      ]
    },
    stabilization: {
      source: "Microbial necromass is not chemically recalcitrant, yet it can persist through mineral association.",
      translation: "微生物残体并非化学抗分解的，但可通过矿物结合而持久存在。",
      notes: [
        ["microbial necromass", "微生物残体"],
        ["chemically recalcitrant", "化学抗分解的；不译为“化学惰性”"],
        ["persist", "持久存在；保留与抗分解性的区别"],
        ["mineral association", "矿物结合；不擅增“吸附”"]
      ]
    }
  };

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
  }

  function renderStats() {
    const container = document.getElementById("analysis-stats");
    const summary = data.analysis.summary;
    const stats = [
      [summary.total, "DOI 唯一文献记录"],
      [summary.multi_theme, "跨主题桥梁文献"],
      [summary.journal_count, "覆盖期刊"],
      [
        `${summary.earliest_year}–${summary.latest_year}`,
        "发表年份跨度"
      ]
    ];
    container.replaceChildren();
    stats.forEach(function (item) {
      const article = node("article", "stat");
      article.append(node("strong", "", String(item[0])), node("span", "", item[1]));
      container.append(article);
    });
  }

  function renderExample(key) {
    const example = examples[key];
    const container = document.getElementById("lab-content");
    if (!example || !container) return;

    const source = node("div", "lab-text");
    source.append(node("small", "", "English source · 教学示例"), node("p", "", example.source));

    const translation = node("div", "lab-text");
    translation.append(
      node("small", "", "Skill 输出 · 中文"),
      node("p", "", example.translation)
    );

    const notes = node("div", "lab-notes");
    example.notes.forEach(function (entry) {
      const warning = entry[0].startsWith("warn:");
      const label = warning ? entry[0].replace("warn:", "") : entry[0];
      const note = node("span", warning ? "lab-note warn" : "lab-note");
      note.textContent = warning ? label + "：" + entry[1] : label + " → " + entry[1];
      notes.append(note);
    });

    container.replaceChildren(source, translation, notes);
  }

  function initLab() {
    const tabs = Array.from(document.querySelectorAll("[data-example]"));
    renderExample("pore");
    tabs.forEach(function (tab, index) {
      tab.addEventListener("click", function () {
        tabs.forEach(function (item) {
          item.setAttribute("aria-selected", String(item === tab));
        });
        renderExample(tab.dataset.example);
      });
      tab.addEventListener("keydown", function (event) {
        if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
        event.preventDefault();
        const direction = event.key === "ArrowRight" ? 1 : -1;
        const nextIndex = (index + direction + tabs.length) % tabs.length;
        tabs[nextIndex].focus();
        tabs[nextIndex].click();
      });
    });
  }

  function searchableText(paper) {
    return [
      paper.id,
      paper.authors,
      paper.first_author,
      paper.year,
      paper.title,
      paper.journal,
      paper.doi,
      paper.focus,
      paper.translation_notes.join(" "),
      paper.themes.map(function (theme) { return themeLabels[theme]; }).join(" "),
      evidenceLabels[paper.evidence_type]
    ].join(" ").toLocaleLowerCase("zh-CN");
  }

  function paperRow(paper) {
    const row = node("tr");
    const idCell = node("td");
    idCell.append(node("span", "paper-id", paper.id), node("br"), node("span", "", String(paper.year)));

    const metaCell = node("td", "paper-meta");
    metaCell.append(
      node("strong", "", paper.title),
      node("small", "", paper.authors + " · " + paper.journal)
    );
    const doi = node("a", "", "DOI: " + paper.doi);
    doi.href = "https://doi.org/" + paper.doi;
    doi.target = "_blank";
    doi.rel = "noopener noreferrer";
    metaCell.append(doi);

    const themeCell = node("td");
    const tags = node("div", "tag-row");
    paper.themes.forEach(function (theme) {
      tags.append(node("span", "tag " + theme, themeLabels[theme]));
    });
    themeCell.append(tags);

    const evidenceCell = node("td");
    evidenceCell.append(node("span", "", evidenceLabels[paper.evidence_type]));

    const focusCell = node("td", "focus");
    focusCell.append(
      node("div", "", paper.focus),
      node("div", "", paper.translation_notes.join(" · "))
    );

    row.append(idCell, metaCell, themeCell, evidenceCell, focusCell);
    return row;
  }

  function initLibrary() {
    const list = document.getElementById("paper-list");
    const count = document.getElementById("result-count");
    const search = document.getElementById("paper-search");
    const theme = document.getElementById("theme-filter");
    const evidence = document.getElementById("evidence-filter");
    const reset = document.getElementById("filter-reset");

    function render() {
      const query = search.value.trim().toLocaleLowerCase("zh-CN");
      const selectedTheme = theme.value;
      const selectedEvidence = evidence.value;
      const matches = data.papers.filter(function (paper) {
        const queryMatch = !query || searchableText(paper).includes(query);
        const themeMatch = !selectedTheme || paper.themes.includes(selectedTheme);
        const evidenceMatch = !selectedEvidence || paper.evidence_type === selectedEvidence;
        return queryMatch && themeMatch && evidenceMatch;
      });

      count.textContent = "当前显示 " + matches.length + " / " + data.papers.length + " 篇；主题为多标签，按证据类型筛选时每篇只计入一类。";
      list.replaceChildren();
      if (!matches.length) {
        const row = node("tr", "empty-row");
        const cell = node("td", "", "没有符合当前条件的记录。");
        cell.colSpan = 5;
        row.append(cell);
        list.append(row);
        return;
      }
      matches.forEach(function (paper) {
        list.append(paperRow(paper));
      });
    }

    search.addEventListener("input", render);
    theme.addEventListener("change", render);
    evidence.addEventListener("change", render);
    reset.addEventListener("click", function () {
      search.value = "";
      theme.value = "";
      evidence.value = "";
      render();
      search.focus();
    });
    render();
  }

  renderStats();
  initLab();
  initLibrary();
}());
