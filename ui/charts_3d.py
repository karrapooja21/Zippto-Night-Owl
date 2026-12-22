"""Static, crisp, high-DPI top-view 3D-relief HTML5 Canvas visualizations.

True orthographic top-down projection with directional elevation shading and
drop shadows — zero perspective warping, zero label collisions, zero motion,
zero CDN dependencies, and lightweight hover tooltips.
"""

import json
import pandas as pd


def render_3d_store_towers(store_df: pd.DataFrame, breakeven_orders: float = 37.1, height: int = 460, metric: str = "orders_per_night") -> str:
    """Static top-view 3D-relief Dark-Store Breakeven Twin (28 stores)."""
    cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    records = []
    for ci, city in enumerate(cities):
        sub = store_df[store_df["city"] == city].sort_values("store_id")
        for si, row in enumerate(sub.itertuples(index=False)):
            records.append({
                "id": str(row.store_id),
                "city": str(row.city),
                "ci": ci,
                "si": si,
                "night_enabled": bool(row.night_enabled),
                "orders": int(row.night_orders),
                "orders_per_night": round(float(row.orders_per_night), 2),
                "cm_per_order": round(float(row.cm_per_order), 2) if pd.notna(row.cm_per_order) else 0.0,
                "var_cm": round(float(row.variable_cm), 2) if pd.notna(row.variable_cm) else 0.0,
                "aov": round(float(row.aov), 2) if pd.notna(row.aov) else 0.0,
                "on_time": round(float(row.on_time_pct), 1) if pd.notna(row.on_time_pct) else 0.0,
                "total_cm": round(float(row.total_cm), 0) if pd.notna(row.total_cm) else 0.0,
            })

    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
  * {{ box-sizing: border-box; font-family: Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; }}
  html, body {{ margin: 0; padding: 0; background: #FFFFFF; overflow: hidden; color: #0F172A; }}
  .wrap {{ position: relative; width: 100%; height: {height}px; border: 1px solid #E2E8F0; border-radius: 14px; background: linear-gradient(180deg, #F8FAFC 0%, #FFFFFF 100%); overflow: hidden; }}
  canvas {{ display: block; width: 100%; height: 100%; }}
  .hud {{ position: absolute; top: 12px; left: 16px; right: 16px; display: flex; justify-content: space-between; align-items: center; pointer-events: none; gap: 10px; }}
  .title-pill {{ background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 10px; padding: 7px 12px; box-shadow: 0 1px 4px rgba(15,23,42,0.05); }}
  .title-pill b {{ font-size: 12.5px; color: #0F172A; display: block; }}
  .title-pill span {{ font-size: 10.5px; color: #64748B; }}
  .be-badge {{ background: #EEF2FF; border: 1px solid #C7D2FE; color: #3730A3; border-radius: 8px; padding: 5px 11px; font-size: 11px; font-weight: 700; }}
  .legend {{ position: absolute; bottom: 10px; left: 16px; display: flex; gap: 14px; align-items: center; background: rgba(255,255,255,0.96); border: 1px solid #E2E8F0; border-radius: 9px; padding: 5px 12px; font-size: 10.5px; color: #334155; pointer-events: none; }}
  .dot {{ display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 5px; vertical-align: middle; }}
  .tip {{ position: absolute; display: none; pointer-events: none; background: rgba(15,23,42,0.96); color: #F8FAFC; padding: 10px 12px; border-radius: 10px; font-size: 11.5px; line-height: 1.45; box-shadow: 0 8px 24px rgba(15,23,42,0.28); min-width: 195px; z-index: 20; }}
  .tip .hd {{ font-weight: 700; font-size: 12.5px; color: #FFF; margin-bottom: 4px; display: flex; justify-content: space-between; gap: 8px; }}
  .tip .badge {{ font-size: 9px; padding: 2px 5px; border-radius: 4px; font-weight: 700; }}
  .tip .row {{ display: flex; justify-content: space-between; color: #CBD5E1; }}
  .tip .row b {{ color: #FFF; }}
</style></head>
<body>
<div class="wrap" id="wrap">
  <canvas id="c"></canvas>
  <div class="hud">
    <div class="title-pill">
      <b>3D Dark-Store Breakeven Twin · 28 Stores (Static Top View)</b>
      <span>Elevation shadow &amp; color show Orders / Store-Night · Hover any store for full P&amp;L</span>
    </div>
    <div class="be-badge">Breakeven Threshold: {float(breakeven_orders):.1f} orders / night</div>
  </div>
  <div class="legend">
    <span><i class="dot" style="background:#10B981;"></i>Above Breakeven</span>
    <span><i class="dot" style="background:#EF4444;"></i>Below Breakeven</span>
    <span><i class="dot" style="background:#CBD5E1;"></i>Day-Only Store</span>
    <span><i class="dot" style="background:#4F46E5;opacity:0.4;"></i>Shadow Depth = Volume</span>
  </div>
  <div class="tip" id="tip"></div>
</div>
<script>
const data = {json.dumps(records)};
const cities = {json.dumps(cities)};
const BE = {float(breakeven_orders)};
const canvas = document.getElementById('c'), ctx = canvas.getContext('2d'), tip = document.getElementById('tip'), wrap = document.getElementById('wrap');
let W = 900, H = {height}, hovered = null, tiles = [];

function resize() {{
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  W = wrap.clientWidth; H = wrap.clientHeight;
  canvas.width = W * dpr; canvas.height = H * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  draw();
}}
window.addEventListener('resize', resize);

function roundRect(x, y, w, h, r) {{
  ctx.beginPath();
  ctx.moveTo(x+r, y); ctx.lineTo(x+w-r, y); ctx.quadraticCurveTo(x+w, y, x+w, y+r);
  ctx.lineTo(x+w, y+h-r); ctx.quadraticCurveTo(x+w, y+h, x+w-r, y+h);
  ctx.lineTo(x+r, y+h); ctx.quadraticCurveTo(x, y+h, x, y+h-r);
  ctx.lineTo(x, y+r); ctx.quadraticCurveTo(x, y, x+r, y); ctx.closePath();
}}

function draw() {{
  ctx.clearRect(0, 0, W, H);
  const padL = 94, padR = 28, padT = 106, padB = 50;
  const gridW = W - padL - padR, gridH = H - padT - padB;
  const colW = gridW / 4, rowH = gridH / 7;
  const maxVal = Math.max(55, BE * 1.1, ...data.map(d => d.orders_per_night));

  // Subtle divider between Night-Enabled (rows 0-3) and Day-Only (rows 4-6)
  const splitY = padT + 4 * rowH;
  ctx.save();
  ctx.strokeStyle = '#94A3B8'; ctx.lineWidth = 1; ctx.setLineDash([5, 4]);
  ctx.beginPath(); ctx.moveTo(padL - 8, splitY); ctx.lineTo(W - padR + 4, splitY); ctx.stroke();
  ctx.restore();

  ctx.font = '700 10px Inter, sans-serif'; ctx.fillStyle = '#475569'; ctx.textAlign = 'right';
  ctx.fillText('NIGHT', padL - 14, padT + 2 * rowH - 2);
  ctx.font = '600 9px Inter, sans-serif'; ctx.fillStyle = '#64748B';
  ctx.fillText('00–04h', padL - 14, padT + 2 * rowH + 10);
  ctx.font = '700 10px Inter, sans-serif'; ctx.fillStyle = '#64748B';
  ctx.fillText('DAY ONLY', padL - 14, padT + 5.5 * rowH + 3);

  // City headers with summary pill
  cities.forEach((city, ci) => {{
    const cx = padL + (ci + 0.5) * colW;
    const ns = data.filter(d => d.city === city && d.night_enabled);
    const avg = ns.length ? ns.reduce((a,b)=>a+b.orders_per_night,0)/ns.length : 0;
    const ok = avg >= BE;
    ctx.font = '700 13px Inter, sans-serif'; ctx.fillStyle = '#0F172A'; ctx.textAlign = 'center';
    ctx.fillText(city, cx, padT - 20);
    ctx.font = '600 9.5px Inter, sans-serif'; ctx.fillStyle = ok ? '#059669' : '#DC2626';
    ctx.fillText(`Avg ${{avg.toFixed(1)}}/night ${{ok ? '▲' : '▼'}}`, cx, padT - 7);
  }});

  tiles = [];
  data.forEach(d => {{
    const gapX = Math.min(22, colW * 0.10), gapY = Math.min(10, rowH * 0.16);
    const w = colW - gapX, h = rowH - gapY;
    const x = padL + d.ci * colW + gapX / 2;
    const y = padT + d.si * rowH + gapY / 2;
    const isHov = hovered && hovered.id === d.id;

    // 3D orthographic elevation extrusion offset based on volume
    const elev = d.night_enabled ? Math.max(3, (d.orders_per_night / maxVal) * 10) : 1.5;
    const above = d.orders_per_night >= BE;

    const sideCol = !d.night_enabled ? '#CBD5E1' : (above ? '#059669' : '#DC2626');
    const faceCol = !d.night_enabled ? '#F1F5F9' : (above ? (isHov ? '#059669' : '#10B981') : (isHov ? '#DC2626' : '#EF4444'));
    const rimCol = !d.night_enabled ? '#CBD5E1' : (isHov ? '#0F172A' : (above ? '#047857' : '#B91C1C'));

    // Ground shadow
    if (d.night_enabled) {{
      roundRect(x + elev * 0.9, y + elev * 0.9, w, h, 8);
      ctx.fillStyle = 'rgba(15,23,42,0.12)'; ctx.fill();
    }}
    // 3D side base (extruded downward-right)
    roundRect(x + elev * 0.45, y + elev * 0.52, w, h, 8);
    ctx.fillStyle = sideCol; ctx.fill();

    // Raised top face
    roundRect(x, y, w, h, 8);
    ctx.fillStyle = faceCol; ctx.fill();
    ctx.strokeStyle = rimCol; ctx.lineWidth = isHov ? 2 : 1; ctx.stroke();

    // Subtle specular top bevel
    roundRect(x + 1, y + 1, w - 2, h * 0.42, 7);
    ctx.fillStyle = d.night_enabled ? 'rgba(255,255,255,0.14)' : 'rgba(255,255,255,0.45)'; ctx.fill();

    // Clean labels
    if (d.night_enabled) {{
      ctx.font = '700 10.5px Inter, sans-serif'; ctx.fillStyle = '#FFFFFF'; ctx.textAlign = 'left';
      ctx.fillText(d.id, x + 10, y + h/2 + 3.5);
      ctx.font = '800 11.5px Inter, sans-serif'; ctx.textAlign = 'right';
      ctx.fillText(`${{d.orders_per_night.toFixed(1)}}/n`, x + w - 10, y + h/2 + 3.5);
    }} else {{
      ctx.font = '600 10px Inter, sans-serif'; ctx.fillStyle = '#64748B'; ctx.textAlign = 'left';
      ctx.fillText(d.id, x + 10, y + h/2 + 3.5);
      ctx.font = '500 9.5px Inter, sans-serif'; ctx.fillStyle = '#94A3B8'; ctx.textAlign = 'right';
      ctx.fillText('Day only', x + w - 10, y + h/2 + 3.5);
    }}
    tiles.push({{ d, x, y, w, h }});
  }});
}}

canvas.addEventListener('mousemove', e => {{
  const r = canvas.getBoundingClientRect(); const mx = e.clientX - r.left, my = e.clientY - r.top;
  const hit = tiles.find(t => mx >= t.x && mx <= t.x + t.w && my >= t.y && my <= t.y + t.h);
  const found = hit ? hit.d : null;
  if (found !== hovered) {{ hovered = found; draw(); }}
  if (found) {{
    const above = found.orders_per_night >= BE;
    const bc = !found.night_enabled ? '#64748B' : (above ? '#10B981' : '#EF4444');
    const bt = !found.night_enabled ? 'DAY ONLY' : (above ? 'ABOVE BE' : 'BELOW BE');
    tip.innerHTML = `<div class="hd"><span>${{found.id}} · ${{found.city}}</span><span class="badge" style="background:${{bc}}">${{bt}}</span></div>
      ${{found.night_enabled ? `
        <div class="row"><span>Night Orders</span><b>${{found.orders.toLocaleString()}}</b></div>
        <div class="row"><span>Orders / Store-Night</span><b>${{found.orders_per_night.toFixed(1)}}</b></div>
        <div class="row"><span>Variable CM / Ord</span><b>₹${{found.var_cm.toFixed(2)}}</b></div>
        <div class="row"><span>Total CM / Ord</span><b style="color:${{found.cm_per_order>=0?'#34D399':'#F87171'}}">₹${{found.cm_per_order.toFixed(2)}}</b></div>
        <div class="row"><span>On-Time %</span><b>${{found.on_time.toFixed(1)}}%</b></div>
        <div class="row"><span>8-Wk Night CM</span><b>₹${{found.total_cm.toLocaleString()}}</b></div>
      ` : `<div class="row"><span>Status</span><b>No Night Shift</b></div>`}}`;
    tip.style.display = 'block';
    tip.style.left = Math.min(W - 215, Math.max(12, mx + 14)) + 'px';
    tip.style.top = Math.min(H - 165, Math.max(12, my - 10)) + 'px';
  }} else tip.style.display = 'none';
}});
canvas.addEventListener('mouseleave', () => {{ hovered = null; tip.style.display = 'none'; draw(); }});
resize();
</script></body></html>"""


def render_3d_hour_week_cityscape(orders_df: pd.DataFrame, metric: str = "orders", height: int = 410) -> str:
    """Static top-view orthographic 3D-relief Hour (00–23) × Week matrix."""
    agg = (
        orders_df.groupby(["week_num", "hour_ist"], as_index=False)
        .agg(orders=("order_id", "count"), cm_po=("contribution_margin", "mean"), gmv=("gmv", "sum"), on_time=("on_time", "mean"))
    )
    weeks = sorted(agg["week_num"].unique().tolist())
    hours = list(range(24))
    lookup = {(int(r.week_num), int(r.hour_ist)): r for r in agg.itertuples(index=False)}
    cells = []
    for wi, w in enumerate(weeks):
        for h in hours:
            r = lookup.get((w, h))
            cells.append({
                "wi": wi, "w": int(w), "h": int(h),
                "orders": int(r.orders) if r else 0,
                "cm_po": round(float(r.cm_po), 2) if r else 0.0,
                "gmv": round(float(r.gmv), 0) if r else 0.0,
                "on_time": round(100 * float(r.on_time), 1) if r else 0.0,
                "is_night": 0 <= h <= 3,
                "is_closed": 4 <= h <= 5,
            })

    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
  * {{ box-sizing: border-box; font-family: Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; }}
  html, body {{ margin: 0; padding: 0; background: #FFFFFF; overflow: hidden; color: #0F172A; }}
  .wrap {{ position: relative; width: 100%; height: {height}px; border: 1px solid #E2E8F0; border-radius: 14px; background: linear-gradient(180deg, #F8FAFC 0%, #FFFFFF 100%); overflow: hidden; }}
  canvas {{ display: block; width: 100%; height: 100%; }}
  .hud {{ position: absolute; top: 12px; left: 16px; right: 16px; display: flex; justify-content: space-between; align-items: center; pointer-events: none; }}
  .pill {{ background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 10px; padding: 6px 12px; box-shadow: 0 1px 4px rgba(15,23,42,0.05); }}
  .pill b {{ font-size: 12.5px; display: block; color: #0F172A; }}
  .pill span {{ font-size: 10.5px; color: #64748B; }}
  .ctrl {{ pointer-events: auto; display: flex; gap: 4px; background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 10px; padding: 4px; }}
  button {{ border: none; background: transparent; color: #475569; font-size: 11px; font-weight: 600; padding: 4px 10px; border-radius: 6px; cursor: pointer; }}
  button:hover {{ background: #EEF2FF; color: #4338CA; }}
  button.active {{ background: #4F46E5; color: #FFFFFF; }}
  .legend {{ position: absolute; bottom: 10px; left: 16px; display: flex; gap: 14px; background: rgba(255,255,255,0.96); border: 1px solid #E2E8F0; border-radius: 9px; padding: 5px 12px; font-size: 10.5px; color: #334155; pointer-events: none; }}
  .sw {{ display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 4px; vertical-align: middle; }}
  .tip {{ position: absolute; display: none; pointer-events: none; background: rgba(15,23,42,0.96); color: #F8FAFC; padding: 9px 11px; border-radius: 9px; font-size: 11px; line-height: 1.45; min-width: 175px; z-index: 20; box-shadow: 0 8px 20px rgba(15,23,42,0.28); }}
  .tip .row {{ display: flex; justify-content: space-between; color: #CBD5E1; }}
  .tip .row b {{ color: #FFF; }}
</style></head>
<body>
<div class="wrap" id="wrap">
  <canvas id="c"></canvas>
  <div class="hud">
    <div class="pill">
      <b>3D Demand &amp; Margin Cityscape · Hour (00–23) × Week (Static Top View)</b>
      <span>Raised relief &amp; shade intensity show magnitude · Hover any cell for exact metrics</span>
    </div>
    <div class="ctrl">
      <button id="mOrders" class="{'active' if metric=='orders' else ''}" onclick="setMetric('orders')">Orders</button>
      <button id="mCM" class="{'active' if metric=='cm_po' else ''}" onclick="setMetric('cm_po')">CM / Order</button>
      <button id="mOT" class="{'active' if metric=='on_time' else ''}" onclick="setMetric('on_time')">On-Time %</button>
    </div>
  </div>
  <div class="legend">
    <span><i class="sw" style="background:#4F46E5;"></i>Night (00–04h)</span>
    <span><i class="sw" style="background:#0EA5E9;"></i>Day (06–24h)</span>
    <span><i class="sw" style="background:#10B981;"></i>Positive CM / High On-Time</span>
    <span><i class="sw" style="background:#EF4444;"></i>Negative CM / Low On-Time</span>
  </div>
  <div class="tip" id="tip"></div>
</div>
<script>
const cells = {json.dumps(cells)};
const weeks = {json.dumps(weeks)};
let metric = {json.dumps(metric)};
const wrap = document.getElementById('wrap'), canvas = document.getElementById('c'), ctx = canvas.getContext('2d'), tip = document.getElementById('tip');
let W = 900, H = {height}, hovered = null, rects = [];

function resize() {{
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  W = wrap.clientWidth; H = wrap.clientHeight;
  canvas.width = W * dpr; canvas.height = H * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  draw();
}}
window.addEventListener('resize', resize);
function setMetric(m) {{
  metric = m;
  ['mOrders','mCM','mOT'].forEach(id => document.getElementById(id).classList.remove('active'));
  document.getElementById(m==='orders'?'mOrders':(m==='cm_po'?'mCM':'mOT')).classList.add('active');
  draw();
}}
function mix(rgb1, rgb2, t) {{
  t = Math.max(0, Math.min(1, t));
  return `rgb(${{Math.round(rgb1[0]+(rgb2[0]-rgb1[0])*t)}},${{Math.round(rgb1[1]+(rgb2[1]-rgb1[1])*t)}},${{Math.round(rgb1[2]+(rgb2[2]-rgb1[2])*t)}})`;
}}
function rr(x,y,w,h,r) {{
  ctx.beginPath(); ctx.moveTo(x+r,y); ctx.lineTo(x+w-r,y); ctx.quadraticCurveTo(x+w,y,x+w,y+r);
  ctx.lineTo(x+w,y+h-r); ctx.quadraticCurveTo(x+w,y+h,x+w-r,y+h); ctx.lineTo(x+r,y+h);
  ctx.quadraticCurveTo(x,y+h,x,y+h-r); ctx.lineTo(x,y+r); ctx.quadraticCurveTo(x,y,x+r,y); ctx.closePath();
}}
function draw() {{
  ctx.clearRect(0, 0, W, H);
  const padL = 54, padR = 20, padT = 72, padB = 58;
  const gW = W - padL - padR, gH = H - padT - padB;
  const nW = Math.max(1, weeks.length);
  const cw = gW / 24, ch = gH / nW;
  const maxOrd = Math.max(1, ...cells.map(c => c.orders));
  const maxCM = Math.max(20, ...cells.map(c => Math.abs(c.cm_po)));

  // Closed window band (04:00 - 06:00)
  const cx0 = padL + 4 * cw, cxW = 2 * cw;
  ctx.fillStyle = '#F1F5F9'; ctx.fillRect(cx0, padT, cxW, gH);
  ctx.save(); ctx.strokeStyle = '#CBD5E1'; ctx.setLineDash([4,3]); ctx.strokeRect(cx0, padT, cxW, gH); ctx.restore();
  ctx.font = '700 8.5px Inter, sans-serif'; ctx.fillStyle = '#94A3B8'; ctx.textAlign = 'center';
  ctx.fillText('CLOSED', cx0 + cxW/2, padT + gH/2 + 3);

  rects = [];
  cells.forEach(c => {{
    if (c.orders === 0) return;
    const gx = Math.min(4, cw * 0.12), gy = Math.min(4, ch * 0.12);
    const x = padL + c.h * cw + gx/2, y = padT + c.wi * ch + gy/2;
    const w = cw - gx, h = ch - gy;
    let fill = '#E2E8F0', elev = 1.5;
    if (metric === 'orders') {{
      const t = c.orders / maxOrd;
      elev = 1 + t * 4.2;
      fill = c.is_night ? mix([224,231,255], [67,56,202], Math.pow(t,0.75)) : mix([224,242,254], [2,132,199], Math.pow(t,0.75));
    }} else if (metric === 'cm_po') {{
      const t = Math.min(1, Math.abs(c.cm_po) / maxCM);
      elev = 1 + t * 4.0;
      fill = c.cm_po >= 0 ? mix([209,250,229], [5,150,105], t) : mix([254,226,226], [220,38,38], t);
    }} else {{
      elev = 1 + (c.on_time / 100) * 3.5;
      fill = c.on_time >= 75 ? mix([167,243,208], [5,150,105], (c.on_time-75)/25) : (c.on_time >= 65 ? '#F59E0B' : '#EF4444');
    }}
    const isHov = hovered && hovered.w===c.w && hovered.h===c.h;
    // Subtle 3D relief extrusion shadow
    rr(x + elev*0.55, y + elev*0.55, w, h, 4);
    ctx.fillStyle = 'rgba(15,23,42,0.12)'; ctx.fill();
    rr(x, y, w, h, 4);
    ctx.fillStyle = fill; ctx.fill();
    ctx.strokeStyle = isHov ? '#0F172A' : 'rgba(255,255,255,0.5)'; ctx.lineWidth = isHov ? 2 : 0.7; ctx.stroke();
    rects.push({{ c, x, y, w, h }});
  }});

  // Clean axes
  ctx.font = '600 9.5px Inter, sans-serif'; ctx.fillStyle = '#475569'; ctx.textAlign = 'center';
  for (let h = 0; h < 24; h++) {{
    if (cw < 28 && h % 2 === 1 && h !== 23) continue;
    ctx.fillText(String(h).padStart(2,'0')+'h', padL + (h+0.5)*cw, padT + gH + 15);
  }}
  ctx.textAlign = 'right';
  weeks.forEach((w, wi) => {{
    ctx.fillText('W'+w, padL - 9, padT + (wi+0.5)*ch + 3.5);
  }});
}}
canvas.addEventListener('mousemove', e => {{
  const r = canvas.getBoundingClientRect(); const mx = e.clientX-r.left, my = e.clientY-r.top;
  const hit = rects.find(b => mx>=b.x && mx<=b.x+b.w && my>=b.y && my<=b.y+b.h);
  const found = hit ? hit.c : null;
  if (found !== hovered) {{ hovered = found; draw(); }}
  if (found) {{
    tip.innerHTML = `<div style="font-weight:700;margin-bottom:3px;color:#fff;">Week ${{found.w}} · ${{String(found.h).padStart(2,'0')}}:00–${{String(found.h+1).padStart(2,'0')}}:00 IST</div>
      <div class="row"><span>Orders</span><b>${{found.orders.toLocaleString()}}</b></div>
      <div class="row"><span>GMV</span><b>₹${{found.gmv.toLocaleString()}}</b></div>
      <div class="row"><span>CM / Order</span><b style="color:${{found.cm_po>=0?'#34D399':'#F87171'}}">₹${{found.cm_po.toFixed(2)}}</b></div>
      <div class="row"><span>On-Time %</span><b>${{found.on_time.toFixed(1)}}%</b></div>`;
    tip.style.display = 'block';
    tip.style.left = Math.min(W-195, Math.max(10, mx+12)) + 'px';
    tip.style.top = Math.min(H-125, Math.max(10, my-10)) + 'px';
  }} else tip.style.display = 'none';
}});
canvas.addEventListener('mouseleave', () => {{ hovered = null; tip.style.display = 'none'; draw(); }});
resize();
</script></body></html>"""


def render_3d_profit_surface(
    delivery_fee: float,
    rider_cost: float,
    store_cost: float,
    discount: float = 10.84,
    city_pins: list = None,
    height: int = 400,
) -> str:
    """Static top-view orthographic profitability contour surface with breakeven curve & non-overlapping pins."""
    pins_json = json.dumps(city_pins or [])
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
  * {{ box-sizing: border-box; font-family: Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; }}
  html, body {{ margin: 0; padding: 0; background: #FFFFFF; overflow: hidden; color: #0F172A; }}
  .wrap {{ position: relative; width: 100%; height: {height}px; border: 1px solid #E2E8F0; border-radius: 14px; background: linear-gradient(180deg, #F8FAFC 0%, #FFFFFF 100%); overflow: hidden; }}
  canvas {{ display: block; width: 100%; height: 100%; }}
  .hud {{ position: absolute; top: 10px; left: 14px; right: 14px; pointer-events: none; }}
  .pill {{ display: inline-block; background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 9px; padding: 5px 11px; box-shadow: 0 1px 4px rgba(15,23,42,0.05); }}
  .pill b {{ font-size: 12px; display: block; }}
  .pill span {{ font-size: 10px; color: #64748B; }}
  .legend {{ position: absolute; bottom: 8px; left: 14px; display: flex; gap: 12px; background: rgba(255,255,255,0.96); border: 1px solid #E2E8F0; border-radius: 8px; padding: 4px 10px; font-size: 10px; pointer-events: none; }}
  .sw {{ display: inline-block; width: 9px; height: 9px; border-radius: 2px; margin-right: 4px; vertical-align: middle; }}
  .tip {{ position: absolute; display: none; pointer-events: none; background: rgba(15,23,42,0.96); color: #F8FAFC; padding: 8px 10px; border-radius: 8px; font-size: 11px; line-height: 1.4; min-width: 155px; z-index: 20; }}
</style></head>
<body>
<div class="wrap" id="wrap">
  <canvas id="c"></canvas>
  <div class="hud">
    <div class="pill">
      <b>Profitability Contour Surface · AOV × Density (Static Top View)</b>
      <span>Fee ₹{delivery_fee:.0f} · Rider ₹{rider_cost:.0f} · Store ₹{store_cost:,.0f}/night · Disc ₹{discount:.1f}</span>
    </div>
  </div>
  <div class="legend">
    <span><i class="sw" style="background:#10B981;"></i>Profit (CM &gt; 0)</span>
    <span><i class="sw" style="background:#F59E0B;"></i>Near Breakeven</span>
    <span><i class="sw" style="background:#EF4444;"></i>Loss (CM &lt; 0)</span>
    <span><i class="sw" style="background:#FFFFFF;border:1.5px dashed #0F172A;"></i>CM = ₹0 Curve</span>
  </div>
  <div class="tip" id="tip"></div>
</div>
<script>
const FEE={delivery_fee}, RIDER={rider_cost}, STORE={store_cost}, DISC={discount}, PKG=7.0, GM=0.22;
const pins = {pins_json};
const wrap = document.getElementById('wrap'), canvas = document.getElementById('c'), ctx = canvas.getContext('2d'), tip = document.getElementById('tip');
let W = 800, H = {height}, pinHits = [];

function resize() {{
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  W = wrap.clientWidth; H = wrap.clientHeight;
  canvas.width = W * dpr; canvas.height = H * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  draw();
}}
window.addEventListener('resize', resize);
function cm(aov, dens) {{ return GM*(aov-DISC)+FEE-RIDER-PKG-(STORE/dens); }}
function colorFor(v) {{
  if (v > 30) return '#059669';
  if (v > 10) return '#10B981';
  if (v > 0) return '#34D399';
  if (v > -15) return '#FBBF24';
  if (v > -40) return '#F87171';
  return '#DC2626';
}}

const aovMin = 300, aovMax = 750, dMin = 12, dMax = 70, NX = 24, NY = 20;

function draw() {{
  ctx.clearRect(0, 0, W, H);
  const padL = 62, padR = 24, padT = 62, padB = 72;
  const gW = W - padL - padR, gH = H - padT - padB;
  const cw = gW / NX, ch = gH / NY;

  for (let i = 0; i < NX; i++) {{
    for (let j = 0; j < NY; j++) {{
      const aov = aovMin + (aovMax - aovMin) * (i + 0.5) / NX;
      const dens = dMax - (dMax - dMin) * (j + 0.5) / NY;
      ctx.fillStyle = colorFor(cm(aov, dens));
      ctx.fillRect(padL + i * cw, padT + j * ch, cw + 0.6, ch + 0.6);
    }}
  }}

  // Subtle grid lines
  ctx.strokeStyle = 'rgba(255,255,255,0.22)'; ctx.lineWidth = 0.6;
  for (let i = 0; i <= NX; i += 4) {{
    ctx.beginPath(); ctx.moveTo(padL + i*cw, padT); ctx.lineTo(padL + i*cw, padT + gH); ctx.stroke();
  }}
  for (let j = 0; j <= NY; j += 4) {{
    ctx.beginPath(); ctx.moveTo(padL, padT + j*ch); ctx.lineTo(padL + gW, padT + j*ch); ctx.stroke();
  }}
  ctx.strokeStyle = '#CBD5E1'; ctx.lineWidth = 1; ctx.strokeRect(padL, padT, gW, gH);

  // Exact analytical breakeven curve: dens = STORE / (GM*(aov-DISC) + FEE - RIDER - PKG)
  ctx.save();
  ctx.beginPath();
  let started = false;
  for (let s = 0; s <= 120; s++) {{
    const aov = aovMin + (aovMax - aovMin) * s / 120;
    const vcm = GM * (aov - DISC) + FEE - RIDER - PKG;
    if (vcm <= 0.5) continue;
    const dens = STORE / vcm;
    if (dens < dMin || dens > dMax) continue;
    const px = padL + (aov - aovMin) / (aovMax - aovMin) * gW;
    const py = padT + (dMax - dens) / (dMax - dMin) * gH;
    if (!started) {{ ctx.moveTo(px, py); started = true; }} else ctx.lineTo(px, py);
  }}
  ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 3.5; ctx.stroke();
  ctx.strokeStyle = '#0F172A'; ctx.lineWidth = 2; ctx.setLineDash([6, 4]); ctx.stroke();
  ctx.restore();

  // Axes
  ctx.font = '600 9.5px Inter, sans-serif'; ctx.fillStyle = '#475569'; ctx.textAlign = 'center';
  [300, 400, 500, 600, 700, 750].forEach(a => {{
    const px = padL + (a - aovMin) / (aovMax - aovMin) * gW;
    ctx.fillText('₹'+a, px, padT + gH + 14);
  }});
  ctx.font = '700 10px Inter, sans-serif'; ctx.fillStyle = '#334155';
  ctx.fillText('Average Order Value (GMV)', padL + gW / 2, padT + gH + 28);

  ctx.textAlign = 'right'; ctx.font = '600 9.5px Inter, sans-serif'; ctx.fillStyle = '#475569';
  [15, 25, 35, 45, 55, 65].forEach(d => {{
    const py = padT + (dMax - d) / (dMax - dMin) * gH;
    ctx.fillText(d, padL - 7, py + 3);
  }});
  ctx.save();
  ctx.translate(16, padT + gH / 2); ctx.rotate(-Math.PI / 2);
  ctx.font = '700 10px Inter, sans-serif'; ctx.fillStyle = '#334155'; ctx.textAlign = 'center';
  ctx.fillText('Orders / Store-Night', 0, 0);
  ctx.restore();

  // Non-overlapping city pins with smart left/right leader labels
  const pinSorted = [...pins].sort((a, b) => b.dens - a.dens);
  const labelSlots = [];
  pinHits = [];
  pinSorted.forEach((pin, idx) => {{
    const px = padL + Math.max(0, Math.min(1, (pin.aov - aovMin)/(aovMax - aovMin))) * gW;
    const py = padT + Math.max(0, Math.min(1, (dMax - pin.dens)/(dMax - dMin))) * gH;
    const val = cm(pin.aov, pin.dens);
    // Alternate label side & prevent vertical overlap
    const side = idx % 2 === 0 ? 1 : -1;
    let ly = py;
    labelSlots.forEach(s => {{ if (s.side === side && Math.abs(s.y - ly) < 22) ly = s.y + 22; }});
    ly = Math.max(padT + 14, Math.min(padT + gH - 12, ly));
    labelSlots.push({{ side, y: ly }});
    const lx = px + side * 66;
    const txt = `${{pin.city}} (₹${{val.toFixed(0)}})`;

    ctx.strokeStyle = '#0F172A'; ctx.lineWidth = 1.2;
    ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(px + side * 14, ly); ctx.lineTo(lx, ly); ctx.stroke();

    ctx.beginPath(); ctx.arc(px, py, 6, 0, Math.PI * 2);
    ctx.fillStyle = val >= 0 ? '#059669' : '#DC2626'; ctx.fill();
    ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 2; ctx.stroke();

    ctx.font = 'bold 9.5px Inter, sans-serif';
    const tw = ctx.measureText(txt).width + 10;
    const bx = side > 0 ? lx : lx - tw;
    ctx.fillStyle = 'rgba(255,255,255,0.95)';
    ctx.strokeStyle = '#CBD5E1'; ctx.lineWidth = 1;
    ctx.fillRect(bx, ly - 9, tw, 17); ctx.strokeRect(bx, ly - 9, tw, 17);
    ctx.fillStyle = '#0F172A'; ctx.textAlign = 'left';
    ctx.fillText(txt, bx + 5, ly + 3);
    pinHits.push({{ ...pin, val, x: px, y: py }});
  }});
}}
canvas.addEventListener('mousemove', e => {{
  const r = canvas.getBoundingClientRect(); const mx = e.clientX-r.left, my = e.clientY-r.top;
  const hit = pinHits.find(p => Math.hypot(mx-p.x, my-p.y) < 16);
  if (hit) {{
    tip.style.display='block';
    tip.innerHTML=`<b>${{hit.city}}</b><br>AOV: ₹${{hit.aov.toFixed(0)}}<br>Density: ${{hit.dens.toFixed(1)}}/night<br>CM/Order: <b style="color:${{hit.val>=0?'#34D399':'#F87171'}}">₹${{hit.val.toFixed(2)}}</b>`;
    tip.style.left=Math.min(W-170,Math.max(10,mx+12))+'px'; tip.style.top=Math.max(10,my-60)+'px';
  }} else tip.style.display='none';
}});
canvas.addEventListener('mouseleave', () => {{ tip.style.display='none'; }});
resize();
</script></body></html>"""
