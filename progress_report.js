const pptxgen = require("pptxgenjs");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const {
  FaRocket, FaDatabase, FaChartLine, FaSearch, FaBell,
  FaCogs, FaLayerGroup, FaCheckCircle, FaClock, FaArrowRight
} = require("react-icons/fa");

function renderIconSvg(IconComponent, color, size = 256) {
  return ReactDOMServer.renderToStaticMarkup(
    React.createElement(IconComponent, { color, size: String(size) })
  );
}

async function iconToBase64Png(IconComponent, color, size = 256) {
  const svg = renderIconSvg(IconComponent, color, size);
  const pngBuffer = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + pngBuffer.toString("base64");
}

// Color palette: Midnight Executive
const C = {
  navy: "0F1B2D",
  darkNavy: "0A1220",
  blue: "1B4F72",
  accent: "2E86C1",
  lightAccent: "85C1E9",
  teal: "0E8C7F",
  white: "FFFFFF",
  offWhite: "F0F4F8",
  lightGray: "D5DADE",
  midGray: "7B8D9E",
  orange: "E67E22",
  red: "E74C3C",
  green: "27AE60",
};

const makeShadow = () => ({ type: "outer", blur: 8, offset: 3, angle: 135, color: "000000", opacity: 0.12 });

async function createPresentation() {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_16x9";
  pres.author = "Frontier Job Posting Monitor";
  pres.title = "Progress Report — March 2026";

  // Pre-render icons
  const icons = {
    rocket: await iconToBase64Png(FaRocket, "#" + C.white),
    database: await iconToBase64Png(FaDatabase, "#" + C.accent),
    chart: await iconToBase64Png(FaChartLine, "#" + C.accent),
    search: await iconToBase64Png(FaSearch, "#" + C.accent),
    bell: await iconToBase64Png(FaBell, "#" + C.accent),
    cogs: await iconToBase64Png(FaCogs, "#" + C.accent),
    layers: await iconToBase64Png(FaLayerGroup, "#" + C.accent),
    check: await iconToBase64Png(FaCheckCircle, "#" + C.green),
    clock: await iconToBase64Png(FaClock, "#" + C.orange),
    arrow: await iconToBase64Png(FaArrowRight, "#" + C.accent),
    checkWhite: await iconToBase64Png(FaCheckCircle, "#" + C.white),
    rocketAccent: await iconToBase64Png(FaRocket, "#" + C.teal),
  };

  // ============================================================
  // SLIDE 1: Title
  // ============================================================
  let s1 = pres.addSlide();
  s1.background = { color: C.navy };
  // Subtle accent bar at top
  s1.addShape(pres.shapes.RECTANGLE, { x: 0, y: 0, w: 10, h: 0.06, fill: { color: C.accent } });
  // Icon
  s1.addImage({ data: icons.rocket, x: 4.25, y: 1.0, w: 0.7, h: 0.7 });
  s1.addText("FRONTIER JOB POSTING MONITOR", {
    x: 0.5, y: 1.85, w: 9, h: 0.7, fontSize: 32, fontFace: "Calibri",
    color: C.white, bold: true, align: "center", charSpacing: 3, margin: 0,
  });
  s1.addText("Progress Report", {
    x: 0.5, y: 2.55, w: 9, h: 0.5, fontSize: 20, fontFace: "Calibri",
    color: C.lightAccent, align: "center", margin: 0,
  });
  // Thin divider
  s1.addShape(pres.shapes.RECTANGLE, { x: 3.5, y: 3.2, w: 3, h: 0.015, fill: { color: C.accent } });
  s1.addText("March 30, 2026", {
    x: 0.5, y: 3.4, w: 9, h: 0.4, fontSize: 14, fontFace: "Calibri",
    color: C.midGray, align: "center", margin: 0,
  });
  // Bottom tagline
  s1.addText([
    { text: "Monitoring AI hiring signals as leading indicators for software disruption", options: { italic: true } }
  ], {
    x: 1, y: 4.6, w: 8, h: 0.4, fontSize: 12, fontFace: "Calibri",
    color: C.midGray, align: "center",
  });

  // ============================================================
  // SLIDE 2: The Thesis
  // ============================================================
  let s2 = pres.addSlide();
  s2.background = { color: C.offWhite };
  s2.addShape(pres.shapes.RECTANGLE, { x: 0, y: 0, w: 10, h: 0.06, fill: { color: C.accent } });
  s2.addText("THE THESIS", {
    x: 0.6, y: 0.3, w: 9, h: 0.5, fontSize: 12, fontFace: "Calibri",
    color: C.accent, bold: true, charSpacing: 4, margin: 0,
  });
  s2.addText("Three-Layer Signal Mapping", {
    x: 0.6, y: 0.7, w: 9, h: 0.5, fontSize: 28, fontFace: "Calibri",
    color: C.navy, bold: true, margin: 0,
  });

  // Three layer cards
  const layers = [
    { num: "1", title: "AI Company Hiring", desc: "Monitor 21 AI companies for domain-specific roles (healthcare experts, legal annotators, etc.)", color: C.accent },
    { num: "2", title: "Industry Verticals", desc: "Classify postings into 13 software verticals (healthcare, finance, legal, cybersecurity...)", color: C.teal },
    { num: "3", title: "Public Tickers", desc: "Map verticals to 61 at-risk public companies with disruption theses (VEEV, DDOG, SNOW...)", color: C.blue },
  ];
  layers.forEach((l, i) => {
    const y = 1.45 + i * 1.25;
    s2.addShape(pres.shapes.RECTANGLE, { x: 0.6, y, w: 8.8, h: 1.05, fill: { color: C.white }, shadow: makeShadow() });
    s2.addShape(pres.shapes.RECTANGLE, { x: 0.6, y, w: 0.07, h: 1.05, fill: { color: l.color } });
    s2.addText(l.num, {
      x: 0.9, y, w: 0.5, h: 1.05, fontSize: 28, fontFace: "Calibri",
      color: l.color, bold: true, align: "center", valign: "middle", margin: 0,
    });
    s2.addText(l.title, {
      x: 1.55, y: y + 0.15, w: 7.5, h: 0.35, fontSize: 16, fontFace: "Calibri",
      color: C.navy, bold: true, margin: 0,
    });
    s2.addText(l.desc, {
      x: 1.55, y: y + 0.5, w: 7.5, h: 0.4, fontSize: 12, fontFace: "Calibri",
      color: C.midGray, margin: 0,
    });
  });

  // Quote
  s2.addText([
    { text: '"', options: { fontSize: 28, color: C.accent, bold: true } },
    { text: " When labs start posting medical domain expert roles, I know a healthcare SaaS company is about to have a very bad quarter. The bullet hasn't been fired, but I can already see it.", options: { fontSize: 11, italic: true, color: C.midGray } },
  ], { x: 0.6, y: 4.85, w: 8.8, h: 0.5, fontFace: "Calibri", margin: 0 });

  // ============================================================
  // SLIDE 3: Data Sources — 21 Companies by Tier
  // ============================================================
  let s3 = pres.addSlide();
  s3.background = { color: C.offWhite };
  s3.addShape(pres.shapes.RECTANGLE, { x: 0, y: 0, w: 10, h: 0.06, fill: { color: C.accent } });
  s3.addText("DATA SOURCES", {
    x: 0.6, y: 0.3, w: 9, h: 0.5, fontSize: 12, fontFace: "Calibri",
    color: C.accent, bold: true, charSpacing: 4, margin: 0,
  });
  s3.addText("21 AI Companies Across 3 Tiers", {
    x: 0.6, y: 0.7, w: 9, h: 0.5, fontSize: 28, fontFace: "Calibri",
    color: C.navy, bold: true, margin: 0,
  });

  // Three tier columns
  const tiers = [
    {
      title: "TIER 1", subtitle: "Foundation Labs", color: C.accent, count: "1,685",
      companies: "OpenAI  |  Anthropic  |  DeepMind\nxAI  |  Mistral  |  Cohere",
      signal: "New vertical entry = critical alert"
    },
    {
      title: "TIER 2", subtitle: "Vertical AI", color: C.teal, count: "1,043",
      companies: "Harvey  |  Sierra  |  Cursor\nCognition  |  Mercor  |  Glean\nScale AI  |  Perplexity  |  ElevenLabs",
      signal: "Cross-vertical expansion = critical"
    },
    {
      title: "TIER 3", subtitle: "AI Infrastructure", color: C.blue, count: "958",
      companies: "Databricks  |  Together AI\nRunway  |  Stability  |  PI",
      signal: "Convergence signal only"
    },
  ];

  tiers.forEach((t, i) => {
    const x = 0.45 + i * 3.1;
    s3.addShape(pres.shapes.RECTANGLE, { x, y: 1.35, w: 2.95, h: 3.85, fill: { color: C.white }, shadow: makeShadow() });
    // Header bar
    s3.addShape(pres.shapes.RECTANGLE, { x, y: 1.35, w: 2.95, h: 0.55, fill: { color: t.color } });
    s3.addText(t.title, {
      x, y: 1.35, w: 2.95, h: 0.3, fontSize: 11, fontFace: "Calibri",
      color: C.white, bold: true, align: "center", charSpacing: 3, margin: 0,
    });
    s3.addText(t.subtitle, {
      x, y: 1.6, w: 2.95, h: 0.3, fontSize: 10, fontFace: "Calibri",
      color: C.white, align: "center", margin: 0,
    });
    // Big number
    s3.addText(t.count, {
      x, y: 2.0, w: 2.95, h: 0.6, fontSize: 32, fontFace: "Calibri",
      color: t.color, bold: true, align: "center", margin: 0,
    });
    s3.addText("postings", {
      x, y: 2.5, w: 2.95, h: 0.25, fontSize: 10, fontFace: "Calibri",
      color: C.midGray, align: "center", margin: 0,
    });
    // Company list
    s3.addText(t.companies, {
      x: x + 0.2, y: 2.85, w: 2.55, h: 1.2, fontSize: 9, fontFace: "Calibri",
      color: C.navy, align: "center", valign: "top", margin: 0,
    });
    // Signal description
    s3.addShape(pres.shapes.RECTANGLE, { x: x + 0.2, y: 4.2, w: 2.55, h: 0.01, fill: { color: C.lightGray } });
    s3.addText(t.signal, {
      x: x + 0.15, y: 4.3, w: 2.65, h: 0.6, fontSize: 9, fontFace: "Calibri",
      color: C.midGray, align: "center", italic: true, margin: 0,
    });
  });

  // Total
  s3.addText("Total: 3,686 live postings scraped via Greenhouse, Ashby, and Lever public APIs", {
    x: 0.6, y: 5.2, w: 8.8, h: 0.3, fontSize: 10, fontFace: "Calibri",
    color: C.midGray, align: "center", margin: 0,
  });

  // ============================================================
  // SLIDE 4: Architecture
  // ============================================================
  let s4 = pres.addSlide();
  s4.background = { color: C.offWhite };
  s4.addShape(pres.shapes.RECTANGLE, { x: 0, y: 0, w: 10, h: 0.06, fill: { color: C.accent } });
  s4.addText("ARCHITECTURE", {
    x: 0.6, y: 0.3, w: 9, h: 0.5, fontSize: 12, fontFace: "Calibri",
    color: C.accent, bold: true, charSpacing: 4, margin: 0,
  });
  s4.addText("Fully In-Housed in Snowflake", {
    x: 0.6, y: 0.7, w: 9, h: 0.5, fontSize: 28, fontFace: "Calibri",
    color: C.navy, bold: true, margin: 0,
  });

  // Architecture flow - 4 boxes with arrows
  const archSteps = [
    { icon: icons.search, title: "SCRAPE", desc: "21 AI company\ncareer APIs", bg: C.accent },
    { icon: icons.database, title: "STORE", desc: "MERGE into\n10 tables", bg: C.teal },
    { icon: icons.cogs, title: "CLASSIFY", desc: "Cortex\nHaiku 4.5", bg: C.blue },
    { icon: icons.bell, title: "ALERT", desc: "Tier-aware\nsignal scores", bg: C.navy },
  ];
  archSteps.forEach((step, i) => {
    const x = 0.5 + i * 2.4;
    const y = 1.45;
    s4.addShape(pres.shapes.RECTANGLE, { x, y, w: 2.1, h: 1.8, fill: { color: step.bg }, shadow: makeShadow() });
    s4.addImage({ data: icons.checkWhite, x: x + 0.8, y: y + 0.2, w: 0.4, h: 0.4 });
    s4.addText(step.title, {
      x, y: y + 0.65, w: 2.1, h: 0.35, fontSize: 13, fontFace: "Calibri",
      color: C.white, bold: true, align: "center", charSpacing: 2, margin: 0,
    });
    s4.addText(step.desc, {
      x, y: y + 1.0, w: 2.1, h: 0.6, fontSize: 10, fontFace: "Calibri",
      color: C.lightAccent, align: "center", margin: 0,
    });
    // Arrow between boxes
    if (i < 3) {
      s4.addText("\u25B6", {
        x: x + 2.1, y: y + 0.55, w: 0.3, h: 0.5, fontSize: 14, fontFace: "Calibri",
        color: C.accent, align: "center", valign: "middle", margin: 0,
      });
    }
  });

  // Tech stack details
  const techDetails = [
    { label: "Compute", value: "Snowflake COMPUTE_WH (XSMALL)" },
    { label: "Scheduler", value: "Snowflake Task — CRON 0 13 * * * America/Los_Angeles" },
    { label: "Procedure", value: "Snowpark Python 3.11 stored procedure" },
    { label: "External Access", value: "Network rule for Greenhouse, Ashby, Lever APIs" },
    { label: "Classification", value: "Snowflake Cortex COMPLETE (Claude Haiku 4.5)" },
    { label: "Auth", value: "RSA key-pair (no MFA required)" },
  ];
  s4.addShape(pres.shapes.RECTANGLE, { x: 0.5, y: 3.5, w: 9, h: 1.85, fill: { color: C.white }, shadow: makeShadow() });
  techDetails.forEach((td, i) => {
    const col = i < 3 ? 0 : 1;
    const row = i % 3;
    const x = 0.8 + col * 4.5;
    const y = 3.6 + row * 0.55;
    s4.addText(td.label, {
      x, y, w: 1.3, h: 0.4, fontSize: 10, fontFace: "Calibri",
      color: C.accent, bold: true, margin: 0,
    });
    s4.addText(td.value, {
      x: x + 1.3, y, w: 3.2, h: 0.4, fontSize: 10, fontFace: "Calibri",
      color: C.navy, margin: 0,
    });
  });

  // ============================================================
  // SLIDE 5: What's Built (Phase 1 Complete)
  // ============================================================
  let s5 = pres.addSlide();
  s5.background = { color: C.offWhite };
  s5.addShape(pres.shapes.RECTANGLE, { x: 0, y: 0, w: 10, h: 0.06, fill: { color: C.accent } });
  s5.addText("PHASE 1 COMPLETE", {
    x: 0.6, y: 0.3, w: 9, h: 0.5, fontSize: 12, fontFace: "Calibri",
    color: C.accent, bold: true, charSpacing: 4, margin: 0,
  });
  s5.addText("Data Pipeline — Live and Scheduled", {
    x: 0.6, y: 0.7, w: 9, h: 0.5, fontSize: 28, fontFace: "Calibri",
    color: C.navy, bold: true, margin: 0,
  });

  // Two columns: completed items + key metrics
  // Left: completed
  const completed = [
    "3 scraper platforms (Greenhouse, Ashby, Lever)",
    "21 AI companies monitored across 3 tiers",
    "10-table Snowflake schema with MERGE upsert",
    "Snowpark stored procedure (fully in-house)",
    "Cortex COMPLETE multi-label classifier",
    "Tier-aware change detection + alert engine",
    "Daily snapshots with content hash diffing",
    "Signal score computation (T1x1.0 + T2x0.5 + T3x0.2)",
    "Snowflake Task scheduled at 1pm Pacific",
  ];

  s5.addShape(pres.shapes.RECTANGLE, { x: 0.5, y: 1.35, w: 5.5, h: 4.0, fill: { color: C.white }, shadow: makeShadow() });
  s5.addShape(pres.shapes.RECTANGLE, { x: 0.5, y: 1.35, w: 0.07, h: 4.0, fill: { color: C.green } });
  s5.addText("Delivered", {
    x: 0.8, y: 1.45, w: 5, h: 0.35, fontSize: 14, fontFace: "Calibri",
    color: C.navy, bold: true, margin: 0,
  });
  completed.forEach((item, i) => {
    s5.addImage({ data: icons.check, x: 0.85, y: 1.9 + i * 0.35, w: 0.18, h: 0.18 });
    s5.addText(item, {
      x: 1.15, y: 1.85 + i * 0.35, w: 4.65, h: 0.3, fontSize: 10, fontFace: "Calibri",
      color: C.navy, margin: 0,
    });
  });

  // Right: key metrics
  s5.addShape(pres.shapes.RECTANGLE, { x: 6.2, y: 1.35, w: 3.3, h: 4.0, fill: { color: C.white }, shadow: makeShadow() });
  s5.addShape(pres.shapes.RECTANGLE, { x: 6.2, y: 1.35, w: 0.07, h: 4.0, fill: { color: C.accent } });
  s5.addText("Key Metrics", {
    x: 6.5, y: 1.45, w: 2.8, h: 0.35, fontSize: 14, fontFace: "Calibri",
    color: C.navy, bold: true, margin: 0,
  });

  const metrics = [
    { num: "3,686", label: "Live postings stored" },
    { num: "21", label: "Companies monitored" },
    { num: "13", label: "Industry verticals" },
    { num: "61", label: "At-risk public tickers" },
    { num: "~40s", label: "Full pipeline runtime" },
    { num: "0", label: "External dependencies" },
  ];
  metrics.forEach((m, i) => {
    const y = 1.95 + i * 0.55;
    s5.addText(m.num, {
      x: 6.5, y, w: 1.1, h: 0.4, fontSize: 22, fontFace: "Calibri",
      color: C.accent, bold: true, margin: 0,
    });
    s5.addText(m.label, {
      x: 7.65, y: y + 0.05, w: 1.7, h: 0.3, fontSize: 10, fontFace: "Calibri",
      color: C.midGray, margin: 0,
    });
  });

  // ============================================================
  // SLIDE 6: Verticals & Tickers snapshot
  // ============================================================
  let s6 = pres.addSlide();
  s6.background = { color: C.offWhite };
  s6.addShape(pres.shapes.RECTANGLE, { x: 0, y: 0, w: 10, h: 0.06, fill: { color: C.accent } });
  s6.addText("COVERAGE", {
    x: 0.6, y: 0.3, w: 9, h: 0.5, fontSize: 12, fontFace: "Calibri",
    color: C.accent, bold: true, charSpacing: 4, margin: 0,
  });
  s6.addText("13 Verticals, 61 Curated Tickers", {
    x: 0.6, y: 0.7, w: 9, h: 0.5, fontSize: 28, fontFace: "Calibri",
    color: C.navy, bold: true, margin: 0,
  });

  // Vertical grid — 2 columns of cards
  const verticals = [
    { name: "Healthcare", tickers: "VEEV, DOCS, HCAT, EVH, PHR, ACCD, DH", count: 7 },
    { name: "Finance", tickers: "NCNO, BILL, UPST, QTWO, FLYW, PGY", count: 6 },
    { name: "Legal", tickers: "LAW, TRI", count: 2 },
    { name: "Cybersecurity", tickers: "CRWD, S, TENB, RPD, VRNS, QLYS", count: 6 },
    { name: "Education", tickers: "DUOL, COUR, UDMY, INST", count: 4 },
    { name: "CX / Contact Center", tickers: "FIVN, NICE, VRNT, LPSN, FRSH, CXM", count: 6 },
    { name: "Data & Analytics", tickers: "SNOW, MDB, CFLT, ESTC, INFA, TDC, PLTR", count: 7 },
    { name: "Dev Tools / Observability", tickers: "DDOG, GTLB, DT, FROG, PD, TEAM", count: 6 },
    { name: "HR & Recruiting", tickers: "WDAY, PCTY, PAYC, DAY", count: 4 },
    { name: "Sales & Marketing", tickers: "HUBS, ZI, YEXT, SEMR, KVYO", count: 5 },
  ];

  verticals.forEach((v, i) => {
    const col = i < 5 ? 0 : 1;
    const row = i % 5;
    const x = 0.5 + col * 4.7;
    const y = 1.35 + row * 0.78;
    s6.addShape(pres.shapes.RECTANGLE, { x, y, w: 4.5, h: 0.65, fill: { color: C.white }, shadow: makeShadow() });
    s6.addShape(pres.shapes.RECTANGLE, { x, y, w: 0.06, h: 0.65, fill: { color: C.accent } });
    s6.addText(v.name, {
      x: x + 0.2, y: y + 0.02, w: 2.5, h: 0.3, fontSize: 11, fontFace: "Calibri",
      color: C.navy, bold: true, margin: 0,
    });
    s6.addText(v.tickers, {
      x: x + 0.2, y: y + 0.3, w: 4.0, h: 0.25, fontSize: 9, fontFace: "Calibri",
      color: C.midGray, margin: 0,
    });
    s6.addText(String(v.count), {
      x: x + 3.8, y, w: 0.5, h: 0.65, fontSize: 16, fontFace: "Calibri",
      color: C.accent, bold: true, align: "center", valign: "middle", margin: 0,
    });
  });

  // Note about remaining 3 verticals
  s6.addText("+ Autonomous Vehicles (2), Robotics (3), Defense & GovTech (3) — each with curated disruption theses", {
    x: 0.6, y: 5.2, w: 8.8, h: 0.3, fontSize: 9, fontFace: "Calibri",
    color: C.midGray, align: "center", italic: true, margin: 0,
  });

  // ============================================================
  // SLIDE 7: Alert System
  // ============================================================
  let s7 = pres.addSlide();
  s7.background = { color: C.offWhite };
  s7.addShape(pres.shapes.RECTANGLE, { x: 0, y: 0, w: 10, h: 0.06, fill: { color: C.accent } });
  s7.addText("ALERT ENGINE", {
    x: 0.6, y: 0.3, w: 9, h: 0.5, fontSize: 12, fontFace: "Calibri",
    color: C.accent, bold: true, charSpacing: 4, margin: 0,
  });
  s7.addText("Tier-Aware Signal Detection", {
    x: 0.6, y: 0.7, w: 9, h: 0.5, fontSize: 28, fontFace: "Calibri",
    color: C.navy, bold: true, margin: 0,
  });

  // Alert table
  const alertHeaders = [
    [
      { text: "Alert Type", options: { bold: true, color: C.white, fill: { color: C.navy }, fontSize: 10, fontFace: "Calibri" } },
      { text: "Tier", options: { bold: true, color: C.white, fill: { color: C.navy }, fontSize: 10, fontFace: "Calibri" } },
      { text: "Condition", options: { bold: true, color: C.white, fill: { color: C.navy }, fontSize: 10, fontFace: "Calibri" } },
      { text: "Severity", options: { bold: true, color: C.white, fill: { color: C.navy }, fontSize: 10, fontFace: "Calibri" } },
    ],
  ];
  const alertRows = [
    ["New Vertical Entry", "T1", "Lab's first-ever posting in a vertical", { text: "CRITICAL", options: { color: C.red, bold: true } }],
    ["Cross-Vertical Expansion", "T2", "Vertical AI company enters new vertical", { text: "CRITICAL", options: { color: C.red, bold: true } }],
    ["Domain Expert Surge", "T1", "5+ new domain-specific roles in one vertical", { text: "WARNING", options: { color: C.orange, bold: true } }],
    ["Velocity Spike", "T2", "30%+ MoM growth in primary vertical", { text: "WARNING", options: { color: C.orange, bold: true } }],
    ["Convergence Signal", "T3", "3+ infra companies signal same vertical in 7 days", { text: "WARNING", options: { color: C.orange, bold: true } }],
    ["Major Growth", "All", "Total posting count up 20%+ in one day", { text: "INFO", options: { color: C.accent, bold: true } }],
    ["Major Shrink", "All", "Total posting count down 20%+ in one day", { text: "INFO", options: { color: C.accent, bold: true } }],
  ];

  const allAlertRows = [...alertHeaders, ...alertRows.map(r => r.map(cell => {
    if (typeof cell === "object") return cell;
    return { text: cell, options: { fontSize: 10, fontFace: "Calibri", color: C.navy } };
  }))];

  s7.addTable(allAlertRows, {
    x: 0.5, y: 1.35, w: 9, colW: [2.2, 0.6, 4.0, 1.2],
    border: { pt: 0.5, color: C.lightGray },
    rowH: [0.35, 0.35, 0.35, 0.35, 0.35, 0.35, 0.35, 0.35],
  });

  // Signal score formula
  s7.addShape(pres.shapes.RECTANGLE, { x: 0.5, y: 4.35, w: 9, h: 0.8, fill: { color: C.navy } });
  s7.addText("Signal Score Formula", {
    x: 0.8, y: 4.4, w: 3, h: 0.3, fontSize: 11, fontFace: "Calibri",
    color: C.lightAccent, bold: true, margin: 0,
  });
  s7.addText("composite_score = (Tier 1 postings x 1.0) + (Tier 2 postings x 0.5) + (Tier 3 postings x 0.2)", {
    x: 0.8, y: 4.7, w: 8.5, h: 0.35, fontSize: 12, fontFace: "Consolas",
    color: C.white, margin: 0,
  });

  // ============================================================
  // SLIDE 8: Next Steps
  // ============================================================
  let s8 = pres.addSlide();
  s8.background = { color: C.navy };
  s8.addShape(pres.shapes.RECTANGLE, { x: 0, y: 0, w: 10, h: 0.06, fill: { color: C.accent } });
  s8.addText("NEXT STEPS", {
    x: 0.6, y: 0.3, w: 9, h: 0.5, fontSize: 12, fontFace: "Calibri",
    color: C.accent, bold: true, charSpacing: 4, margin: 0,
  });
  s8.addText("Roadmap", {
    x: 0.6, y: 0.7, w: 9, h: 0.5, fontSize: 28, fontFace: "Calibri",
    color: C.white, bold: true, margin: 0,
  });

  const phases = [
    { phase: "PHASE 2", title: "API + Dashboard", items: "FastAPI endpoints  |  Next.js dashboard  |  Sankey diagram (Labs \u2192 Verticals \u2192 Tickers)  |  Trend charts", status: "Next", statusColor: C.orange },
    { phase: "PHASE 3", title: "Incumbent Tracking", items: "Monitor target public companies' AI hiring  |  Attacker vs. defender velocity  |  Two-sided signal", status: "Planned", statusColor: C.midGray },
    { phase: "PHASE 4", title: "Enhancements", items: "Slack/email alert dispatch  |  LLM weekly digest  |  Meta AI scraper  |  Stock price correlation", status: "Future", statusColor: C.midGray },
  ];

  phases.forEach((p, i) => {
    const y = 1.4 + i * 1.3;
    s8.addShape(pres.shapes.RECTANGLE, { x: 0.5, y, w: 9, h: 1.1, fill: { color: C.darkNavy }, shadow: makeShadow() });
    s8.addShape(pres.shapes.RECTANGLE, { x: 0.5, y, w: 0.07, h: 1.1, fill: { color: p.statusColor } });
    s8.addText(p.phase, {
      x: 0.85, y: y + 0.1, w: 1.2, h: 0.3, fontSize: 10, fontFace: "Calibri",
      color: C.accent, bold: true, charSpacing: 2, margin: 0,
    });
    s8.addText(p.title, {
      x: 0.85, y: y + 0.35, w: 6, h: 0.3, fontSize: 16, fontFace: "Calibri",
      color: C.white, bold: true, margin: 0,
    });
    s8.addText(p.items, {
      x: 0.85, y: y + 0.65, w: 7, h: 0.35, fontSize: 10, fontFace: "Calibri",
      color: C.midGray, margin: 0,
    });
    // Status badge
    s8.addShape(pres.shapes.RECTANGLE, { x: 8.2, y: y + 0.35, w: 1.0, h: 0.3, fill: { color: p.statusColor } });
    s8.addText(p.status, {
      x: 8.2, y: y + 0.35, w: 1.0, h: 0.3, fontSize: 9, fontFace: "Calibri",
      color: C.white, bold: true, align: "center", valign: "middle", margin: 0,
    });
  });

  // Bottom summary
  s8.addShape(pres.shapes.RECTANGLE, { x: 3, y: 5.0, w: 4, h: 0.015, fill: { color: C.accent } });
  s8.addText("Phase 1 complete. Pipeline is live and collecting data daily.", {
    x: 1, y: 5.1, w: 8, h: 0.35, fontSize: 12, fontFace: "Calibri",
    color: C.lightAccent, align: "center", italic: true, margin: 0,
  });

  // Save
  await pres.writeFile({ fileName: "/Users/yimengwang/Desktop/Development/frontier-job-posting-monitor/Frontier_Monitor_Progress_Report.pptx" });
  console.log("Presentation saved!");
}

createPresentation().catch(console.error);
