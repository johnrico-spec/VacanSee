from datetime import datetime
import glob
import os
from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)

FLOORS = {
    "2nd Floor": {f"2F-P{i}": True for i in range(1, 6)},
    "3rd Floor": {f"3F-P{i}": True for i in range(1, 6)},
}
LAST_UPDATED = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
RECEIPT_LOG = "/home/parksmart/vacansee/receipts.log"

SELECT_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>VACANSEE</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; user-select: none; }
    body {
      background: #08142b;
      color: #ffffff;
      font-family: system-ui, -apple-system, sans-serif;
      height: 100vh;
      display: flex;
      flex-direction: column;
      padding: 14px 16px 18px;
      gap: 14px;
    }
    header { text-align: center; padding: 2px 0; }
    h1 {
      font-size: 36px;
      font-weight: 900;
      letter-spacing: 2px;
      color: #2094f3;
      line-height: 1.05;
    }
    p {
      font-size: 16px;
      font-weight: 600;
      color: #e2e8f0;
      margin-top: 2px;
    }
    .grid {
      flex: 1;
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
    }
    .card {
      border: 3px solid #32cd56;
      border-radius: 18px;
      background: #1a9e3b;
      color: #ffffff;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 10px;
      cursor: pointer;
    }
    .card:active { transform: scale(0.98); }
    .card.full {
      background: #dc2626;
      border-color: #f87171;
    }
    .floor {
      font-size: 30px;
      font-weight: 900;
      letter-spacing: 1px;
    }
    .count {
      font-size: 52px;
      font-weight: 900;
      line-height: 1;
    }
    .badge {
      background: #0f5132;
      border: 1px solid #32cd56;
      color: #ffffff;
      padding: 6px 20px;
      border-radius: 999px;
      font-size: 15px;
      font-weight: 800;
      letter-spacing: 0.8px;
    }
    .card.full .badge {
      background: #7f1d1d;
      border-color: #fca5a5;
    }
    #status {
      text-align: center;
      font-size: 15px;
      font-weight: 700;
      min-height: 20px;
      color: #4ade80;
    }
  </style>
</head>
<body>
  <header>
    <h1>VACANSEE</h1>
    <p>Tap an available floor</p>
  </header>
  <main class="grid">
    <button id="card-2nd" class="card" onclick="issue('2nd Floor')">
      <div class="floor">2ND FLOOR</div>
      <div id="count-2nd" class="count">5/5</div>
      <div id="badge-2nd" class="badge">AVAILABLE</div>
    </button>
    <button id="card-3rd" class="card" onclick="issue('3rd Floor')">
      <div class="floor">3RD FLOOR</div>
      <div id="count-3rd" class="count">5/5</div>
      <div id="badge-3rd" class="badge">AVAILABLE</div>
    </button>
  </main>
  <div id="status"></div>
  <script>
    function render(floors) {
      for (const [name, key] of [["2nd Floor", "2nd"], ["3rd Floor", "3rd"]]) {
        const vals = Object.values(floors[name] || {});
        const total = vals.length || 5;
        const open = vals.filter(Boolean).length;
        document.getElementById(`count-${key}`).textContent = `${open}/${total}`;
        document.getElementById(`badge-${key}`).textContent = open > 0 ? "AVAILABLE" : "FULL";
        document.getElementById(`card-${key}`).classList.toggle("full", open === 0);
      }
    }
    async function refresh() {
      const d = await (await fetch("/api/slots")).json();
      render(d.floors);
    }
    async function issue(floor) {
      const st = document.getElementById("status");
      st.style.color = "#38bdf8";
      st.textContent = `Issuing ticket for ${floor}...`;
      const d = await (await fetch("/api/ticket", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ floor })
      })).json();
      if (d.floors) render(d.floors);
      if (d.ok) {
        st.style.color = "#4ade80";
        st.textContent = `Ticket ${d.ticket_no} (${d.bay_id}) — ${d.printer_status}`;
      } else {
        st.style.color = "#f87171";
        st.textContent = d.error || "Floor is FULL";
      }
    }
    refresh();
    setInterval(refresh, 3000);
  </script>
</body>
</html>"""

MONITOR_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>VACANSEE Monitor</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { background: #f1f5f9; color: #0f172a; font-family: system-ui, sans-serif; padding: 24px; display: flex; flex-direction: column; gap: 18px; }
    .top { display: flex; justify-content: space-between; align-items: center; }
    .title { font-size: 32px; font-weight: 900; color: #0284c7; }
    .badge { background: #00e676; color: #fff; padding: 10px 20px; border-radius: 999px; font-size: 20px; font-weight: 800; }
    .sec { background: #ffffff; border: 2px solid #cbd5e1; border-radius: 18px; padding: 18px; margin-bottom: 14px; }
    .hdr { display: flex; justify-content: space-between; margin-bottom: 14px; font-size: 22px; font-weight: 800; }
    .grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; }
    .slot { border-radius: 12px; padding: 18px 8px; text-align: center; font-size: 18px; font-weight: 800; color: #ffffff; }
    .open { background: #00e676; }
    .closed { background: #ef4444; }
  </style>
</head>
<body>
  <div class="top">
    <div class="title">2ND &amp; 3RD FLOOR PARKING</div>
    <div id="total" class="badge">10 / 10 OPEN</div>
  </div>
  <div id="floors"></div>
  <script>
    async function refresh() {
      const d = await (await fetch("/api/slots")).json();
      let openAll = 0, totalAll = 0, html = "";
      for (const [name, bays] of Object.entries(d.floors)) {
        const entries = Object.entries(bays);
        const open = entries.filter(([, v]) => Boolean(v)).length;
        openAll += open; totalAll += entries.length;
        html += `<section class="sec"><div class="hdr"><span>${name.toUpperCase()}</span><span>${open} / ${entries.length} OPEN</span></div><div class="grid">` +
          entries.map(([b, v]) => `<div class="slot ${v ? 'open' : 'closed'}">${b} · ${v ? 'OPEN' : 'FULL'}</div>`).join("") +
          `</div></section>`;
      }
      document.getElementById("floors").innerHTML = html;
      document.getElementById("total").textContent = `${openAll} / ${totalAll} OPEN`;
    }
    refresh();
    setInterval(refresh, 2000);
  </script>
</body>
</html>"""

def print_receipt(floor_label, bay_id, ticket_no):
    text = (
        "================================\n"
        "            VACANSEE            \n"
        "      PARKING TICKET / PASS     \n"
        "================================\n"
        f"Ticket : {ticket_no}\n"
        f"Floor  : {floor_label}\n"
        f"Bay    : {bay_id}\n"
        f"Issued : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        "--------------------------------\n"
        "Please keep ticket for exit.\n\n\n"
    )
    os.makedirs(os.path.dirname(RECEIPT_LOG), exist_ok=True)
    with open(RECEIPT_LOG, "a", encoding="utf-8") as f:
        f.write(text)
    for dev in sorted(glob.glob("/dev/usb/lp*")):
        try:
            with open(dev, "wb") as p:
                p.write(b"\x1b@" + text.encode("cp437", errors="replace") + b"\x1d\x56\x42\x00")
            return f"printed:{dev}"
        except OSError:
            continue
    return "logged_only"

@app.route("/")
@app.route("/select")
def select_page():
    return render_template_string(SELECT_HTML)

@app.route("/monitor")
def monitor_page():
    return render_template_string(MONITOR_HTML)

@app.route("/api/slots")
def api_slots():
    return jsonify({"floors": FLOORS, "last_updated": LAST_UPDATED})

@app.route("/api/ticket", methods=["POST"])
def api_ticket():
    global LAST_UPDATED
    floor = (request.get_json(silent=True) or {}).get("floor", "2nd Floor")
    bays = FLOORS.get(floor)
    if not bays:
        return jsonify({"ok": False, "error": "Unknown floor"}), 400
    bay_id = next((k for k, v in bays.items() if v), None)
    if not bay_id:
        return jsonify({"ok": False, "error": f"{floor} is FULL", "floors": FLOORS}), 409
    bays[bay_id] = False
    LAST_UPDATED = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ticket_no = datetime.now().strftime("VK-%H%M%S")
    status = print_receipt(floor, bay_id, ticket_no)
    return jsonify({"ok": True, "ticket_no": ticket_no, "bay_id": bay_id, "printer_status": status, "floors": FLOORS})

@app.route("/api/reset", methods=["POST"])
def api_reset():
    global LAST_UPDATED
    for floor_key in FLOORS:
        prefix = "2F" if floor_key.startswith("2nd") else "3F"
        FLOORS[floor_key] = {f"{prefix}-P{i}": True for i in range(1, 6)}
    LAST_UPDATED = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return jsonify({"ok": True, "floors": FLOORS})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
