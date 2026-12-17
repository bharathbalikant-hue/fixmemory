"""Self-contained responsive HTML5 web interface served at `/` by FastAPI (ideal for Vercel)."""

LANDING_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>FixMemory · Solar Field AI</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700;800&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
  <style>
    :root {
      --navy: #0A2E5C;
      --navy-dark: #072247;
      --orange: #EA580C;
      --orange-hover: #C2410C;
      --bg: #FFFFFF;
      --surface: #F4F6FA;
      --border: #E2E8F0;
      --text: #0F172A;
      --muted: #475569;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: 'Inter', system-ui, -apple-system, sans-serif;
      color: var(--text);
      background:
        radial-gradient(circle at 12% 10%, rgba(251, 146, 60, 0.14), transparent 42%),
        radial-gradient(circle at 88% 18%, rgba(14, 116, 144, 0.12), transparent 45%),
        linear-gradient(180deg, rgba(248, 250, 252, 0.88) 0%, rgba(241, 245, 249, 0.95) 100%),
        url('/assets/solar-hero-bg.jpg') center top / cover fixed no-repeat;
      line-height: 1.5;
    }
    .container { max-width: 1200px; margin: 0 auto; padding: 0 18px; }
    /* Navbar */
    .navbar {
      position: sticky; top: 0; z-index: 50;
      background: rgba(255, 255, 255, 0.72);
      backdrop-filter: blur(16px) saturate(160%);
      -webkit-backdrop-filter: blur(16px) saturate(160%);
      border-bottom: 1px solid rgba(255, 255, 255, 0.80);
      box-shadow: 0 6px 20px rgba(10, 46, 92, 0.06);
    }
    .nav-inner {
      display: flex; align-items: center; justify-content: space-between;
      gap: 16px; min-height: 66px;
    }
    .brand { display: flex; align-items: center; gap: 10px; text-decoration: none; cursor: pointer; }
    .brand-logo {
      width: 36px; height: 36px; border-radius: 8px;
      background: linear-gradient(135deg, var(--navy) 0%, var(--orange) 100%);
      color: #fff; font-weight: 800; font-size: 16px;
      display: inline-flex; align-items: center; justify-content: center;
      box-shadow: 0 4px 12px rgba(234, 88, 12, 0.28);
    }
    .brand-title {
      font-family: 'Barlow Condensed', sans-serif; font-size: 23px; font-weight: 800;
      color: var(--navy); letter-spacing: 0.02em; line-height: 1;
    }
    .brand-sub { font-size: 11px; font-weight: 600; color: #475569; }
    .nav-links { display: flex; align-items: center; gap: 6px; }
    .nav-btn {
      border: none; background: transparent; color: var(--text); font-weight: 600;
      font-size: 14px; padding: 8px 13px; border-radius: 7px; cursor: pointer;
    }
    .nav-btn:hover { background: rgba(255, 255, 255, 0.7); color: var(--navy); }
    .nav-btn.active { background: rgba(255, 247, 237, 0.9); color: var(--orange); }
    .btn-primary {
      background: var(--orange); color: #fff; border: none; font-weight: 700;
      font-size: 14px; padding: 10px 18px; border-radius: 7px; cursor: pointer;
      display: inline-flex; align-items: center; justify-content: center; gap: 6px;
    }
    .btn-primary:hover { background: var(--orange-hover); }
    .btn-secondary {
      background: rgba(255, 255, 255, 0.78); color: var(--navy);
      border: 1px solid rgba(255, 255, 255, 0.85);
      backdrop-filter: blur(8px);
      font-weight: 700; font-size: 14px; padding: 10px 18px; border-radius: 7px; cursor: pointer;
    }
    .btn-secondary:hover { background: #fff; }
    .hamburger {
      display: none; background: rgba(255, 255, 255, 0.8); border: 1px solid var(--border);
      border-radius: 7px; padding: 8px 12px; font-weight: 700; color: var(--navy); cursor: pointer;
    }
    /* Hero */
    .hero {
      position: relative; overflow: hidden;
      background:
        linear-gradient(125deg, rgba(7, 25, 52, 0.80) 0%, rgba(10, 46, 92, 0.62) 55%, rgba(180, 83, 9, 0.45) 100%),
        url('/assets/solar-hero-bg.jpg') center / cover no-repeat;
      border: 1px solid rgba(255, 255, 255, 0.25);
      border-radius: 18px; padding: 40px 36px 54px 36px; margin-top: 18px; color: #fff;
      box-shadow: 0 18px 42px rgba(7, 25, 52, 0.25);
    }
    .hero::after {
      content: ""; position: absolute; top: -40px; right: -55px; width: 250px; height: 140%;
      background: linear-gradient(180deg, rgba(234,88,12,0.55), rgba(249,115,22,0.20));
      transform: skewX(-16deg); opacity: 0.35; pointer-events: none;
    }
    .hero-grid {
      position: relative; z-index: 1; display: grid;
      grid-template-columns: 1.5fr 1fr; gap: 28px; align-items: center;
    }
    .eyebrow {
      display: inline-flex; align-items: center; gap: 8px; font-size: 12px;
      font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase;
      color: #FED7AA; background: rgba(15, 23, 42, 0.38);
      backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px);
      border: 1px solid rgba(255, 255, 255, 0.22);
      padding: 5px 12px; border-radius: 999px; margin-bottom: 12px;
    }
    .dot { width: 8px; height: 8px; border-radius: 999px; background: #FB923C; display: inline-block; }
    .hero h1 {
      font-family: 'Barlow Condensed', sans-serif; font-size: 44px; font-weight: 800;
      line-height: 1.03; text-transform: uppercase; margin: 0 0 14px 0;
      text-shadow: 0 2px 14px rgba(2, 12, 27, 0.38);
    }
    .hero-lead { color: #F1F5F9; font-size: 14px; max-width: 560px; margin: 0 0 16px 0; }
    .checks { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px 18px; margin-bottom: 20px; font-size: 14px; }
    .check-item { display: flex; align-items: center; gap: 8px; font-weight: 500; color: #F8FAFC; }
    .check-icon {
      width: 18px; height: 18px; border-radius: 999px; background: var(--orange);
      color: #fff; font-size: 11px; font-weight: 800; display: inline-flex;
      align-items: center; justify-content: center; flex-shrink: 0;
    }
    .hero-actions { display: flex; flex-wrap: wrap; gap: 10px; }
    .hero-card {
      background: rgba(15, 23, 42, 0.48);
      backdrop-filter: blur(20px) saturate(165%);
      -webkit-backdrop-filter: blur(20px) saturate(165%);
      color: #fff; border-radius: 16px; padding: 22px;
      border: 1px solid rgba(255, 255, 255, 0.28);
      border-top: 3px solid #FB923C;
      box-shadow: 0 14px 32px rgba(2,12,27,0.35);
    }
    .hero-card > div:nth-child(2) { color: #fff !important; }
    .mini-stats { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; margin-top: 12px; }
    .mini-stat {
      background: rgba(255, 255, 255, 0.12);
      border: 1px solid rgba(255, 255, 255, 0.22);
      border-radius: 10px; padding: 10px 12px;
    }
    .mini-val { font-size: 22px; font-weight: 800; color: #fff; line-height: 1.1; }
    .mini-lbl { font-size: 11px; font-weight: 600; color: #E2E8F0; }
    /* Floating Quick Diagnosis Card */
    .quick-card {
      position: relative; z-index: 5;
      background: rgba(255, 255, 255, 0.78);
      backdrop-filter: blur(18px) saturate(160%);
      -webkit-backdrop-filter: blur(18px) saturate(160%);
      border: 1px solid rgba(255, 255, 255, 0.85);
      border-radius: 14px; padding: 18px 20px; margin: -26px 14px 16px 14px;
      box-shadow: 0 12px 30px rgba(10, 46, 92, 0.10);
    }
    .quick-row {
      display: grid; grid-template-columns: 2.6fr 1.1fr 1.1fr auto; gap: 10px; margin-top: 10px;
    }
    input, select, textarea {
      width: 100%; padding: 10px 12px; border: 1px solid #CBD5E1; border-radius: 7px;
      font-family: inherit; font-size: 14px; background: rgba(255, 255, 255, 0.90); color: var(--text);
    }
    input:focus, select:focus, textarea:focus { outline: 2px solid rgba(234, 88, 12, 0.25); border-color: var(--orange); }
    .presets { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
    .preset-chip {
      background: rgba(255, 255, 255, 0.72); border: 1px solid rgba(203, 213, 225, 0.9); color: var(--navy);
      border-radius: 999px; padding: 5px 12px; font-size: 12px; font-weight: 600; cursor: pointer;
    }
    .preset-chip:hover { border-color: var(--orange); color: var(--orange); }
    /* Brand strip */
    .brands {
      display: flex; flex-wrap: wrap; justify-content: space-around; align-items: center; gap: 12px 20px;
      padding: 14px 18px; margin: 14px 0 22px 0;
      background: rgba(255, 255, 255, 0.70);
      backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
      border: 1px solid rgba(255, 255, 255, 0.80);
      box-shadow: 0 6px 20px rgba(10, 46, 92, 0.05);
      border-radius: 12px; color: var(--navy); font-family: 'Barlow Condensed', sans-serif;
      font-weight: 700; font-size: 19px; letter-spacing: 0.08em;
    }
    /* Sections */
    .section-hdr { text-align: center; margin: 26px 0 16px 0; }
    .section-eyebrow { font-size: 12px; font-weight: 700; letter-spacing: 0.08em; color: var(--orange); text-transform: uppercase; }
    .section-title {
      font-family: 'Barlow Condensed', sans-serif; font-size: 32px; font-weight: 800;
      color: var(--navy); text-transform: uppercase; margin: 4px 0;
    }
    .grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }
    .grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
    .card {
      background: rgba(255, 255, 255, 0.76);
      backdrop-filter: blur(16px) saturate(150%);
      -webkit-backdrop-filter: blur(16px) saturate(150%);
      border: 1px solid rgba(255, 255, 255, 0.82);
      box-shadow: 0 8px 24px rgba(10, 46, 92, 0.06);
      border-radius: 14px; padding: 20px; display: flex; flex-direction: column;
    }
    .chat-band {
      background:
        linear-gradient(135deg, rgba(7, 25, 52, 0.86) 0%, rgba(10, 46, 92, 0.78) 100%),
        url('/assets/solar-hero-bg.jpg') center bottom / cover no-repeat;
      border: 1px solid rgba(255, 255, 255, 0.24);
      border-radius: 18px; padding: 28px; color: #fff; margin: 24px 0;
      box-shadow: 0 16px 36px rgba(7, 25, 52, 0.20);
    }
    .chat-shell {
      background: rgba(15, 23, 42, 0.54);
      backdrop-filter: blur(18px) saturate(160%); -webkit-backdrop-filter: blur(18px) saturate(160%);
      border: 1px solid rgba(255, 255, 255, 0.22);
      border-radius: 14px; padding: 16px 18px; margin-top: 14px;
    }
    .chat-topbar {
      display: flex; align-items: center; justify-content: space-between;
      padding-bottom: 10px; margin-bottom: 14px;
      border-bottom: 1px solid rgba(255, 255, 255, 0.14);
      font-size: 12px; font-weight: 700; letter-spacing: 0.05em; color: #E2E8F0;
    }
    .chat-stream { display: flex; flex-direction: column; gap: 12px; }
    .chat-row { display: flex; align-items: flex-end; gap: 10px; opacity: 0; }
    .chat-row.tech { justify-content: flex-end; }
    .chat-row.ai { justify-content: flex-start; }
    .chat-avatar {
      width: 30px; height: 30px; border-radius: 999px; font-size: 12px; font-weight: 800;
      display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
    }
    .chat-avatar.ai { background: linear-gradient(135deg, #EA580C, #FB923C); color: #fff; }
    .chat-avatar.tech { background: rgba(255,255,255,0.22); border: 1px solid rgba(255,255,255,0.35); color: #fff; }
    .chat-bubble { max-width: 78%; border-radius: 14px; padding: 10px 14px; font-size: 13px; line-height: 1.45; }
    .chat-row.tech .chat-bubble {
      background: linear-gradient(135deg, rgba(234,88,12,0.92), rgba(249,115,22,0.88));
      color: #fff; border-bottom-right-radius: 4px; box-shadow: 0 6px 18px rgba(234,88,12,0.25);
    }
    .chat-row.ai .chat-bubble {
      background: rgba(255,255,255,0.14); border: 1px solid rgba(255,255,255,0.24);
      color: #F8FAFC; border-bottom-left-radius: 4px;
    }
    .chat-tag {
      display: block; font-size: 10px; font-weight: 700; text-transform: uppercase;
      letter-spacing: 0.06em; color: #FED7AA; margin-bottom: 3px;
    }
    .typing { display: inline-flex; align-items: center; gap: 5px; padding: 2px 4px; }
    .typing span {
      width: 6px; height: 6px; border-radius: 999px; background: #FDBA74;
      animation: typingDot 1.2s infinite ease-in-out;
    }
    .typing span:nth-child(2) { animation-delay: 0.2s; }
    .typing span:nth-child(3) { animation-delay: 0.4s; }
    @keyframes typingDot {
      0%, 80%, 100% { transform: translateY(0); opacity: 0.45; }
      40% { transform: translateY(-4px); opacity: 1; }
    }
    @keyframes chatStep1 {
      0%, 4% { opacity: 0; transform: translateY(10px); }
      10%, 92% { opacity: 1; transform: translateY(0); }
      97%, 100% { opacity: 0; transform: translateY(-4px); }
    }
    @keyframes chatStep2 {
      0%, 18% { opacity: 0; transform: translateY(10px); }
      26%, 92% { opacity: 1; transform: translateY(0); }
      97%, 100% { opacity: 0; transform: translateY(-4px); }
    }
    @keyframes chatStep3 {
      0%, 40% { opacity: 0; transform: translateY(10px); }
      48%, 92% { opacity: 1; transform: translateY(0); }
      97%, 100% { opacity: 0; transform: translateY(-4px); }
    }
    @keyframes chatStep4 {
      0%, 62% { opacity: 0; transform: translateY(10px); }
      70%, 92% { opacity: 1; transform: translateY(0); }
      97%, 100% { opacity: 0; transform: translateY(-4px); }
    }
    .chat-row.m1 { animation: chatStep1 11s infinite; }
    .chat-row.m2 { animation: chatStep2 11s infinite; }
    .chat-row.m3 { animation: chatStep3 11s infinite; }
    .chat-row.m4 { animation: chatStep4 11s infinite; }
    .avatar {
      width: 44px; height: 44px; border-radius: 999px; color: #fff; font-weight: 800;
      font-size: 18px; display: inline-flex; align-items: center; justify-content: center; margin: 0 auto 8px auto;
    }
    .site-cols { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px 14px; margin-top: 12px; }
    .site-item { display: flex; align-items: center; gap: 8px; font-size: 13px; }
    .site-dot {
      width: 18px; height: 18px; border-radius: 999px; background: var(--orange); color: #fff;
      font-size: 11px; font-weight: 800; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
    }
    #fleet-map { width: 100%; height: 320px; border-radius: 10px; border: 1px solid var(--border); }
    .view-panel { display: none; padding: 18px 0; }
    .view-panel.active { display: block; }
    .diag-box {
      background: #fff; border: 1px solid var(--border); border-left: 4px solid var(--orange);
      border-radius: 10px; padding: 18px 20px; margin: 14px 0;
    }
    .diag-md h1, .diag-md h2, .diag-md h3, .diag-md h4 { color: var(--navy); margin-top: 12px; margin-bottom: 6px; }
    .table-wrap { overflow-x: auto; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { text-align: left; padding: 10px 12px; border-bottom: 1px solid var(--border); }
    th { background: var(--surface); color: var(--navy); font-weight: 700; }
    .pill {
      display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700;
      background: #FFF7ED; color: var(--orange);
    }
    footer {
      background: var(--navy-dark); color: #CBD5E1; border-radius: 12px;
      padding: 20px 24px; margin: 28px 0 22px 0;
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; font-size: 13px;
    }
    @media (max-width: 960px) {
      .hero-grid, .grid-3, .grid-2 { grid-template-columns: 1fr; }
      .quick-row { grid-template-columns: 1fr 1fr; }
      .hero h1 { font-size: 34px; }
    }
    @media (max-width: 680px) {
      .nav-links, .nav-cta-desktop { display: none; }
      .nav-links.open {
        display: flex; flex-direction: column; align-items: stretch;
        position: absolute; top: 66px; left: 0; right: 0; background: #fff;
        padding: 12px 18px; border-bottom: 1px solid var(--border);
      }
      .hamburger { display: inline-block; }
      .hero { padding: 24px 18px 40px 18px; }
      .hero h1 { font-size: 28px; }
      .checks, .quick-row, .site-cols { grid-template-columns: 1fr; }
      .chat-band { padding: 18px 14px; }
      .chat-bubble { max-width: 88%; font-size: 12px; }
      .quick-card { margin: -18px 4px 14px 4px; }
    }
  </style>
</head>
<body>
  <header class="navbar">
    <div class="container nav-inner">
      <div class="brand" onclick="switchView('home')">
        <div class="brand-logo">FM</div>
        <div>
          <div class="brand-title">FIXMEMORY</div>
          <div class="brand-sub">Solar Field AI</div>
        </div>
      </div>
      <nav id="navLinks" class="nav-links">
        <button class="nav-btn active" data-view="home" onclick="switchView('home')">Home</button>
        <button class="nav-btn" data-view="diagnose" onclick="switchView('diagnose')">Diagnose</button>
        <button class="nav-btn" data-view="log" onclick="switchView('log')">Log Repair</button>
        <button class="nav-btn" data-view="map" onclick="switchView('map')">Fleet Map</button>
        <button class="nav-btn" data-view="records" onclick="switchView('records')">Records</button>
      </nav>
      <div style="display:flex; gap:10px; align-items:center;">
        <span id="livePulse" style="font-size:12px; font-weight:700; color:#16A34A; background:rgba(220,252,231,0.85); padding:4px 10px; border-radius:999px; border:1px solid rgba(22,163,74,0.25);">● Live</span>
        <button class="btn-primary nav-cta-desktop" onclick="switchView('log')">+ Report Fix</button>
        <button class="hamburger" onclick="toggleMobileMenu()">Menu ☰</button>
      </div>
    </div>
  </header>

  <main class="container">
    <!-- HOME / LANDING PAGE -->
    <section id="view-home" class="view-panel active">
      <div class="hero">
        <div class="hero-grid">
          <div>
            <h1>Solar field team's most trusted AI repair memory &amp; diagnostics</h1>
            <p class="hero-lead">
              Instant inverter fault troubleshooting backed by every past repair, spare part replacement,
              and field resolution across your solar installations.
            </p>
            <div class="checks">
              <div class="check-item"><span class="check-icon">✓</span>24/7 Fault Memory Recall</div>
              <div class="check-item"><span class="check-icon">✓</span>Same-Visit Resolution Steps</div>
              <div class="check-item"><span class="check-icon">✓</span>AI-Verified Root Causes</div>
              <div class="check-item"><span class="check-icon">✓</span>Full Site &amp; Parts History</div>
            </div>
            <div class="hero-actions">
              <button class="btn-primary" onclick="switchView('diagnose')">Start AI Diagnosis</button>
              <button class="btn-secondary" onclick="switchView('log')">Log Completed Repair</button>
            </div>
          </div>
          <div class="hero-card">
            <div style="font-size:12px; font-weight:700; letter-spacing:0.08em; text-transform:uppercase; color:var(--orange);">Field Operations Snapshot</div>
            <div style="font-family:'Barlow Condensed',sans-serif; font-size:24px; font-weight:700; color:var(--navy);">Ready for Dispatch</div>
            <div class="mini-stats">
              <div class="mini-stat"><div class="mini-val" id="statTotal">0</div><div class="mini-lbl">Logged Repairs</div></div>
              <div class="mini-stat"><div class="mini-val" id="statResolved">0</div><div class="mini-lbl">Verified Fixes</div></div>
              <div class="mini-stat"><div class="mini-val" id="statSites">0</div><div class="mini-lbl">Solar Sites</div></div>
              <div class="mini-stat"><div class="mini-val" id="statTechs">0</div><div class="mini-lbl">Technicians</div></div>
            </div>
          </div>
        </div>
      </div>

      <!-- Floating Quick Diagnosis Bar -->
      <div class="quick-card">
        <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:6px; align-items:center;">
          <strong style="color:var(--navy);">Run instant field diagnosis</strong>
          <span style="font-size:12px; color:var(--muted);">Search historical inverter faults, root causes, and spare parts</span>
        </div>
        <div class="quick-row">
          <input id="homeQuery" type="text" value="" placeholder="Describe inverter issue, brand, or error code..." />
          <input id="homeSite" type="text" placeholder="Site name" />
          <input id="homeErr" type="text" placeholder="Error code" />
          <button class="btn-primary" onclick="runDiagnosisFromHome()">Diagnose</button>
        </div>
        <div id="homePresets" class="presets"></div>
      </div>

      <div class="brands">
        <span>GROWATT</span><span>SUNGROW</span><span>LUMINOUS</span><span>FRONIUS</span><span>GOODWE</span><span>HUAWEI</span>
      </div>

      <div class="section-hdr">
        <div class="section-eyebrow">• SERVICES OVERVIEW</div>
        <div class="section-title">Complete solar field intelligence — diagnose, log &amp; track</div>
      </div>
      <div class="grid-3">
        <div class="card">
          <h3 style="margin:0 0 8px 0; color:var(--navy);">Fault diagnostics</h3>
          <p style="color:var(--muted); font-size:14px; flex:1;">Look up error codes like Error 117, ISO Fault, or State 560 and get step-by-step checks and spare part lists.</p>
          <button class="btn-secondary" onclick="switchView('diagnose')">Open diagnostics</button>
        </div>
        <div class="card">
          <h3 style="margin:0 0 8px 0; color:var(--navy);">Field note capture</h3>
          <p style="color:var(--muted); font-size:14px; flex:1;">Paste rough technician updates or submit a structured repair report—automatically parsed and retained.</p>
          <button class="btn-secondary" onclick="switchView('log')">Log a repair</button>
        </div>
        <div class="card">
          <h3 style="margin:0 0 8px 0; color:var(--navy);">Fleet map &amp; analytics</h3>
          <p style="color:var(--muted); font-size:14px; flex:1;">Monitor site incident hotspots, inverter brand trends, and verified resolution rates across coverage zones.</p>
          <button class="btn-secondary" onclick="switchView('map')">Explore fleet map</button>
        </div>
      </div>

      <div class="chat-band">
        <div style="font-size:12px; font-weight:700; letter-spacing:0.08em; color:#FDBA74; text-transform:uppercase;">LIVE AI WORKFLOW</div>
        <div style="font-family:'Barlow Condensed',sans-serif; font-size:28px; font-weight:700;">INTERACTIVE FIELD DIAGNOSTICS &amp; MEMORY LOOP</div>
        <div class="chat-shell">
          <div class="chat-topbar">
            <span>⚡ FIXMEMORY FIELD ASSISTANT</span>
            <span class="typing" aria-label="Live thinking"><span></span><span></span><span></span></span>
          </div>
          <div class="chat-stream">
            <div class="chat-row tech m1">
              <div class="chat-bubble">
                <span class="chat-tag">01 · Technician Input</span>
                Inverter tripped mid-shift with zero AC export — checking past team repairs for this fault.
              </div>
              <div class="chat-avatar tech">FT</div>
            </div>
            <div class="chat-row ai m2">
              <div class="chat-avatar ai">AI</div>
              <div class="chat-bubble">
                <span class="chat-tag">02 · Real-Time Memory Recall</span>
                Found matching site repair history: inspect DC isolator terminals, relay continuity, and string voltage.
              </div>
            </div>
            <div class="chat-row ai m3">
              <div class="chat-avatar ai">AI</div>
              <div class="chat-bubble">
                <span class="chat-tag">03 · Actionable Checklist</span>
                Isolate PV + AC breakers first, test thermal hotspot, replace damaged module, and verify export load.
              </div>
            </div>
            <div class="chat-row tech m4">
              <div class="chat-bubble">
                <span class="chat-tag">04 · Resolution Retained</span>
                Fault resolved &amp; verified — logged fix into live team memory for instant recall next time.
              </div>
              <div class="chat-avatar tech">FT</div>
            </div>
          </div>
        </div>
      </div>

      <div class="section-hdr">
        <div class="section-eyebrow">• VERIFIED FIELD RESOLUTIONS</div>
        <div class="section-title">What our technicians resolved recently</div>
      </div>
      <div id="recentCasesGrid" class="grid-3"></div>

      <div class="grid-2" style="margin-top:22px;">
        <div class="card">
          <div style="font-size:12px; font-weight:700; letter-spacing:0.08em; color:var(--orange); text-transform:uppercase;">• SERVICE AREAS</div>
          <h3 style="font-family:'Barlow Condensed',sans-serif; font-size:28px; font-weight:800; color:var(--navy); margin:4px 0 8px 0; text-transform:uppercase;">Serving Hyderabad solar sites &amp; fleet</h3>
          <p style="font-size:13px; color:var(--muted); margin:0 0 8px 0;">Field repair intelligence covers residential rooftops and commercial PV installations across Greater Hyderabad.</p>
          <div id="serviceSitesList" class="site-cols"></div>
        </div>
        <div class="card">
          <strong style="color:var(--navy); margin-bottom:10px;">Live solar incident map</strong>
          <div id="fleet-map"></div>
        </div>
      </div>
    </section>

    <!-- DIAGNOSE VIEW -->
    <section id="view-diagnose" class="view-panel">
      <div class="card">
        <h2 style="margin:0 0 6px 0; color:var(--navy);">AI Field Diagnosis &amp; Repair Recall</h2>
        <p style="margin:0 0 12px 0; color:var(--muted); font-size:14px;">Ask about any inverter error code, symptom, or site to retrieve past repairs and troubleshooting steps.</p>
        <div class="quick-row" style="margin-top:0;">
          <input id="diagQuery" type="text" value="" placeholder="Describe inverter issue, brand, or error code..." />
          <input id="diagSite" type="text" placeholder="Site (optional)" />
          <input id="diagErr" type="text" placeholder="Error code (optional)" />
          <button class="btn-primary" onclick="executeDiagnosis()">Diagnose</button>
        </div>
        <div id="diagPresets" class="presets"></div>
      </div>
      <div id="diagResultArea"></div>
    </section>

    <!-- LOG REPAIR VIEW -->
    <section id="view-log" class="view-panel">
      <div class="grid-2">
        <div class="card">
          <h3 style="margin:0 0 6px 0; color:var(--navy);">Quick Note (AI Auto-Extract)</h3>
          <p style="color:var(--muted); font-size:13px; margin-top:0;">Paste rough technician notes; FixMemory structures and saves them automatically.</p>
          <div style="display:grid; gap:10px;">
            <input id="qlTech" type="text" value="" placeholder="Technician name" />
            <input id="qlSite" type="text" placeholder="Site name (optional)" />
            <textarea id="qlNotes" rows="5" placeholder="Paste technician notes, inverter brand, error code, root cause, and parts replaced..."></textarea>
            <button class="btn-primary" onclick="submitQuickLog()">Save Repair Report</button>
            <div id="qlFeedback" style="font-size:13px;"></div>
          </div>
        </div>
        <div class="card">
          <h3 style="margin:0 0 6px 0; color:var(--navy);">Structured Field Form</h3>
          <div style="display:grid; gap:10px;">
            <div class="grid-2">
              <input id="fSite" type="text" placeholder="Site *" />
              <input id="fBrand" type="text" value="" placeholder="Inverter Brand *" />
            </div>
            <div class="grid-2">
              <input id="fEquip" type="text" placeholder="Equipment Model *" />
              <input id="fErr" type="text" placeholder="Error Code" />
            </div>
            <div class="grid-2">
              <input id="fTech" type="text" value="" placeholder="Technician Name" />
              <select id="fSev">
                <option value="low">Severity: Low</option>
                <option value="medium" selected>Severity: Medium</option>
                <option value="high">Severity: High</option>
                <option value="critical">Severity: Critical</option>
              </select>
            </div>
            <input id="fParts" type="text" placeholder="Parts replaced (comma-separated)" />
            <textarea id="fSymptom" rows="2" placeholder="Observed symptom *"></textarea>
            <textarea id="fResolution" rows="2" placeholder="Resolution / fix applied *"></textarea>
            <button class="btn-primary" onclick="submitStructuredForm()">Save Structured Repair</button>
            <div id="fFeedback" style="font-size:13px;"></div>
          </div>
        </div>
      </div>
    </section>

    <!-- FLEET MAP VIEW -->
    <section id="view-map" class="view-panel">
      <div class="card">
        <h2 style="margin:0 0 6px 0; color:var(--navy);">Fleet Coverage &amp; Incident Breakdown</h2>
        <p style="margin:0 0 12px 0; color:var(--muted); font-size:14px;">Regional coverage across Hyderabad solar installations and brand incident distribution.</p>
        <div id="brandBreakdown" class="site-cols" style="margin-bottom:14px;"></div>
        <div id="fleet-map-tab" style="width:100%; height:380px; border-radius:10px; border:1px solid var(--border);"></div>
      </div>
    </section>

    <!-- RECORDS VIEW -->
    <section id="view-records" class="view-panel">
      <div class="card">
        <div style="display:flex; flex-wrap:wrap; justify-content:space-between; gap:10px; align-items:center; margin-bottom:12px;">
          <h2 style="margin:0; color:var(--navy);">Field Repair Records</h2>
          <div style="display:flex; gap:8px; flex-wrap:wrap;">
            <input id="recSearch" type="text" placeholder="Search error code, site, or brand..." oninput="renderRecordsTable()" style="width:240px;" />
            <button class="btn-secondary" onclick="loadRepairs()">Refresh</button>
          </div>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>Site</th><th>Brand</th><th>Error Code</th><th>Severity</th><th>Technician</th><th>Resolution</th><th></th></tr>
            </thead>
            <tbody id="recordsTbody"></tbody>
          </table>
        </div>
      </div>
    </section>

    <footer>
      <div><strong style="color:#fff;">FIXMEMORY · SOLAR FIELD AI</strong><br/>Persistent field engineering knowledge for inverter diagnostics &amp; maintenance teams.</div>
      <div id="footerSummary">Loading fleet metrics...</div>
    </footer>
  </main>

  <script>
    let allRepairs = [];
    let homeMap = null;
    let homeLayer = null;
    let tabMap = null;
    let tabLayer = null;

    function escapeHtml(str) {
      return String(str ?? "").replace(/[&<>"']/g, s => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
      }[s]));
    }

    function toggleMobileMenu() {
      document.getElementById("navLinks").classList.toggle("open");
    }

    function switchView(view) {
      document.querySelectorAll(".view-panel").forEach(el => el.classList.remove("active"));
      document.getElementById("view-" + view).classList.add("active");
      document.querySelectorAll(".nav-btn").forEach(btn => {
        btn.classList.toggle("active", btn.dataset.view === view);
      });
      document.getElementById("navLinks").classList.remove("open");
      if (view === "home" && homeMap) setTimeout(() => homeMap.invalidateSize(), 150);
      if (view === "map") renderTabMap();
    }

    function usePreset(query) {
      document.getElementById("homeQuery").value = query;
      document.getElementById("diagQuery").value = query;
      switchView("diagnose");
      executeDiagnosis();
    }

    function runDiagnosisFromHome() {
      document.getElementById("diagQuery").value = document.getElementById("homeQuery").value;
      document.getElementById("diagSite").value = document.getElementById("homeSite").value;
      document.getElementById("diagErr").value = document.getElementById("homeErr").value;
      switchView("diagnose");
      executeDiagnosis();
    }

    async function loadRepairs() {
      const resp = await fetch("/api/repairs");
      allRepairs = await resp.json();
      const resolved = allRepairs.filter(r => r.status === "resolved").length;
      const sites = [...new Set(allRepairs.map(r => r.site).filter(Boolean))];
      const techs = [...new Set(allRepairs.map(r => r.technician).filter(Boolean))];

      document.getElementById("statTotal").textContent = allRepairs.length;
      document.getElementById("statResolved").textContent = resolved;
      document.getElementById("statSites").textContent = sites.length;
      document.getElementById("statTechs").textContent = techs.length;
      document.getElementById("footerSummary").textContent =
        `${allRepairs.length} Repairs Logged · ${sites.length} Active Sites · ${techs.length} Technicians`;

      renderRecentCases();
      renderDynamicPresets();
      renderServiceAreas();
      renderHomeMap();
      renderRecordsTable();
      renderBrandBreakdown();
      if (document.getElementById("view-map").classList.contains("active")) renderTabMap();
    }

    function renderDynamicPresets() {
      const chips = allRepairs.slice(0, 4).map(r => {
        const label = escapeHtml(`${r.site} · ${r.error_code || r.inverter_brand}`);
        const q = `How was ${r.error_code || r.equipment} at ${r.site} resolved?`;
        return `<button class="preset-chip" onclick='usePreset(${JSON.stringify(q)})'>${label}</button>`;
      }).join("");
      const emptyHint = `<span style="font-size:12px; color:#64748B;">No repairs logged yet — log a field repair to build real-time diagnostic memory.</span>`;
      const html = chips || emptyHint;
      document.getElementById("homePresets").innerHTML = html;
      document.getElementById("diagPresets").innerHTML = html;
    }

    function renderRecentCases() {
      const grid = document.getElementById("recentCasesGrid");
      if (!allRepairs.length) {
        grid.innerHTML = `
          <div class="card" style="grid-column:1 / -1; text-align:center;">
            <h3 style="margin:0 0 6px 0; color:var(--navy);">No field repairs logged yet</h3>
            <p style="color:var(--muted); font-size:14px; margin:0 0 12px 0;">Submit your first real repair report to start building live team diagnostics.</p>
            <div><button class="btn-primary" onclick="switchView('log')">Log First Repair</button></div>
          </div>
        `;
        return;
      }
      const colors = ["#B91C1C", "#16A34A", "#1D4ED8"];
      grid.innerHTML = allRepairs.slice(0, 3).map((rec, i) => {
        const initial = escapeHtml((rec.technician || "F")[0].toUpperCase());
        const snippet = escapeHtml((rec.resolution || rec.symptom || "").slice(0, 165));
        const q = `How was ${rec.error_code || rec.equipment} at ${rec.site} resolved?`;
        return `
          <div class="card" style="text-align:center;">
            <div class="avatar" style="background:${colors[i % 3]};">${initial}</div>
            <div style="font-weight:800; font-size:14px; color:var(--navy); text-transform:uppercase;">${escapeHtml(rec.technician)}</div>
            <div style="font-size:12px; color:#64748B;">${escapeHtml(rec.site)} · ${escapeHtml(rec.error_code || "Repair")}</div>
            <div style="color:var(--orange); font-size:13px; margin:4px 0 8px 0;">★★★★★ <span style="color:#475569; font-size:11px; font-weight:700;">${escapeHtml((rec.severity || "").toUpperCase())}</span></div>
            <div style="font-size:12px; font-weight:600; margin-bottom:6px;">${escapeHtml(rec.equipment)}</div>
            <p style="font-size:13px; color:#334155; flex:1; margin:0 0 12px 0;">"${snippet}..."</p>
            <button class="btn-secondary" onclick='usePreset(${JSON.stringify(q)})'>Inspect Fix →</button>
          </div>
        `;
      }).join("");
    }

    function renderServiceAreas() {
      const counts = {};
      allRepairs.forEach(r => { counts[r.site] = (counts[r.site] || 0) + 1; });
      const sites = Object.keys(counts);
      if (!sites.length) {
        document.getElementById("serviceSitesList").innerHTML = `<div style="color:#64748B; font-size:13px;">Sites appear automatically as repairs are logged.</div>`;
        return;
      }
      document.getElementById("serviceSitesList").innerHTML = sites.map(s => `
        <div class="site-item">
          <span class="site-dot">•</span>
          <strong>${escapeHtml(s)}</strong>
          <span style="color:#64748B; font-size:12px;">(${counts[s]} fix${counts[s] === 1 ? "" : "es"})</span>
        </div>
      `).join("");
    }

    function renderHomeMap() {
      if (typeof L === "undefined") return;
      if (!homeMap) {
        homeMap = L.map("fleet-map").setView([17.44, 78.39], 11);
        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: "© OpenStreetMap" }).addTo(homeMap);
        homeLayer = L.layerGroup().addTo(homeMap);
      }
      homeLayer.clearLayers();
      allRepairs.filter(r => r.latitude && r.longitude).forEach(r => {
        L.circleMarker([r.latitude, r.longitude], { radius: 8, color: "#EA580C", fillColor: "#EA580C", fillOpacity: 0.85 })
          .bindPopup(`<strong>${escapeHtml(r.site)}</strong><br/>${escapeHtml(r.equipment)}<br/>${escapeHtml(r.error_code)}`)
          .addTo(homeLayer);
      });
    }

    function renderTabMap() {
      if (typeof L === "undefined") return;
      setTimeout(() => {
        if (!tabMap) {
          tabMap = L.map("fleet-map-tab").setView([17.44, 78.39], 11);
          L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: "© OpenStreetMap" }).addTo(tabMap);
          tabLayer = L.layerGroup().addTo(tabMap);
        }
        tabLayer.clearLayers();
        allRepairs.filter(r => r.latitude && r.longitude).forEach(r => {
          L.circleMarker([r.latitude, r.longitude], { radius: 9, color: "#0A2E5C", fillColor: "#EA580C", fillOpacity: 0.9 })
            .bindPopup(`<strong>${escapeHtml(r.site)}</strong><br/>${escapeHtml(r.equipment)}<br/>${escapeHtml(r.error_code)}`)
            .addTo(tabLayer);
        });
        tabMap.invalidateSize();
      }, 120);
    }

    function renderBrandBreakdown() {
      const counts = {};
      allRepairs.forEach(r => { counts[r.inverter_brand] = (counts[r.inverter_brand] || 0) + 1; });
      document.getElementById("brandBreakdown").innerHTML = Object.entries(counts).map(([brand, n]) => `
        <div class="site-item"><span class="site-dot">${n}</span><strong>${escapeHtml(brand)}</strong></div>
      `).join("");
    }

    function simpleMarkdown(text) {
      return escapeHtml(text)
        .replace(/^### (.*)$/gm, "<h4>$1</h4>")
        .replace(/^## (.*)$/gm, "<h3>$1</h3>")
        .replace(/\\*\\*(.*?)\\*\\*/g, "<strong>$1</strong>")
        .replace(/\\n/g, "<br/>");
    }

    async function executeDiagnosis() {
      const query = document.getElementById("diagQuery").value.trim();
      const site = document.getElementById("diagSite").value.trim() || null;
      const error_code = document.getElementById("diagErr").value.trim() || null;
      const area = document.getElementById("diagResultArea");
      if (!query) return;
      area.innerHTML = `<div class="diag-box">Analyzing repair memory...</div>`;
      const resp = await fetch("/api/diagnose", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, site, error_code, include_reflect: true }),
      });
      const data = await resp.json();
      const refs = (data.recalled_memories || []).map((m, i) => `
        <div style="background:var(--surface); border-radius:8px; padding:10px 12px; margin-top:8px; font-size:13px;">
          <strong>#${i + 1} · ${escapeHtml((m.metadata || {}).site || "Site")} · ${escapeHtml((m.metadata || {}).error_code || "Repair")}</strong>
          <div style="margin-top:4px; color:#334155;">${escapeHtml(m.text)}</div>
        </div>
      `).join("");
      area.innerHTML = `
        <div class="diag-box">
          <div style="font-size:12px; font-weight:700; color:var(--orange); text-transform:uppercase;">Diagnostic Recommendation</div>
          <div class="diag-md" style="margin-top:8px;">${simpleMarkdown(data.diagnosis_markdown || "")}</div>
          ${refs ? `<h4 style="color:var(--navy); margin-top:16px;">Cited Historical Repairs</h4>${refs}` : ""}
        </div>
      `;
    }

    async function submitQuickLog() {
      const raw_notes = document.getElementById("qlNotes").value.trim();
      const technician = document.getElementById("qlTech").value.trim() || "Field Tech";
      const site_hint = document.getElementById("qlSite").value.trim();
      const fb = document.getElementById("qlFeedback");
      if (raw_notes.length < 5) { fb.textContent = "Please enter at least 5 characters."; return; }
      fb.textContent = "Extracting & saving repair...";
      const resp = await fetch("/api/repairs/quick-log", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ raw_notes, technician, site_hint, save_immediately: true }),
      });
      const data = await resp.json();
      fb.innerHTML = `<strong style="color:#16A34A;">Saved ${escapeHtml(data.saved_record.id)} for ${escapeHtml(data.saved_record.site)}!</strong>`;
      document.getElementById("qlNotes").value = "";
      await loadRepairs();
    }

    async function submitStructuredForm() {
      const site = document.getElementById("fSite").value.trim();
      const equipment = document.getElementById("fEquip").value.trim();
      const symptom = document.getElementById("fSymptom").value.trim();
      const resolution = document.getElementById("fResolution").value.trim();
      const fb = document.getElementById("fFeedback");
      if (!site || !equipment || symptom.length < 3 || resolution.length < 3) {
        fb.textContent = "Site, Equipment, Symptom, and Resolution are required.";
        return;
      }
      const parts = document.getElementById("fParts").value.split(",").map(s => s.trim()).filter(Boolean);
      const resp = await fetch("/api/repairs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          site,
          equipment,
          inverter_brand: document.getElementById("fBrand").value.trim() || "Solar",
          error_code: document.getElementById("fErr").value.trim(),
          technician: document.getElementById("fTech").value.trim() || "Field Tech",
          severity: document.getElementById("fSev").value,
          parts_replaced: parts,
          symptom,
          resolution,
        }),
      });
      const saved = await resp.json();
      fb.innerHTML = `<strong style="color:#16A34A;">Saved ${escapeHtml(saved.id)}!</strong>`;
      await loadRepairs();
    }

    function renderRecordsTable() {
      const q = (document.getElementById("recSearch").value || "").toLowerCase();
      const rows = allRepairs.filter(r => !q || (r.summary_text || "").toLowerCase().includes(q) || (r.site || "").toLowerCase().includes(q));
      document.getElementById("recordsTbody").innerHTML = rows.map(r => `
        <tr>
          <td><strong>${escapeHtml(r.site)}</strong></td>
          <td>${escapeHtml(r.inverter_brand)}</td>
          <td>${escapeHtml(r.error_code)}</td>
          <td><span class="pill">${escapeHtml((r.severity || "").toUpperCase())}</span></td>
          <td>${escapeHtml(r.technician)}</td>
          <td>${escapeHtml((r.resolution || "").slice(0, 90))}</td>
          <td><button class="btn-secondary" style="padding:4px 10px; font-size:12px;" onclick="deleteRecord('${escapeHtml(r.id)}')">Delete</button></td>
        </tr>
      `).join("");
    }

    async function deleteRecord(id) {
      await fetch(`/api/repairs/${encodeURIComponent(id)}`, { method: "DELETE" });
      await loadRepairs();
    }

    function connectRealtimeStream() {
      loadRepairs();
      if (typeof EventSource !== "undefined") {
        const es = new EventSource("/api/stream");
        es.onmessage = () => { loadRepairs(); };
        es.onerror = () => {
          const badge = document.getElementById("livePulse");
          if (badge) badge.textContent = "● Syncing";
        };
        es.onopen = () => {
          const badge = document.getElementById("livePulse");
          if (badge) badge.textContent = "● Live";
        };
      }
      setInterval(loadRepairs, 10000);
    }

    connectRealtimeStream();
  </script>
</body>
</html>
"""
