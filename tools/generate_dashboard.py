import json
from pathlib import Path

# Load data
analyzed_live = json.loads(Path("C:/Users/Admin/Desktop/Nova/data/live_minh_thu_analyzed.json").read_text(encoding="utf-8"))
gdoc_url = "https://docs.google.com/document/d/1ZzoyhSkbeh9e-RxIh9v-AMhxG6Jjw8EpAf22vi1CzlA/edit?usp=sharing"

html_dashboard = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Báo Cáo Tỷ Lệ Tương Tác Fanpage Minh Thư - Tâm Linh Ship Mỹ</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
  <style>
    :root {{
      --primary: #2563eb;
      --primary-dark: #1e40af;
      --primary-light: #eff6ff;
      --success: #10b981;
      --warning: #f59e0b;
      --danger: #ef4444;
      --bg: #f8fafc;
      --surface: #ffffff;
      --border: #e2e8f0;
      --text-main: #0f172a;
      --text-muted: #64748b;
    }}
    * {{
      box-sizing: border-box;
      margin: 0;
      padding: 0;
      font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    }}
    body {{
      background: var(--bg);
      color: var(--text-main);
      padding: 30px 20px;
      line-height: 1.5;
    }}
    .container {{
      max-width: 1300px;
      margin: 0 auto;
    }}
    header {{
      background: linear-gradient(135deg, #1e3a8a 0%, #1e40af 50%, #3b82f6 100%);
      color: white;
      padding: 32px 36px;
      border-radius: 16px;
      margin-bottom: 24px;
      box-shadow: 0 10px 25px -5px rgba(30, 58, 138, 0.25);
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 20px;
    }}
    .header-text h1 {{
      font-size: 24px;
      font-weight: 800;
      letter-spacing: -0.5px;
      margin-bottom: 8px;
    }}
    .header-text p {{
      font-size: 14px;
      opacity: 0.9;
    }}
    .header-badges {{
      display: flex;
      gap: 10px;
      margin-top: 12px;
      flex-wrap: wrap;
    }}
    .tag {{
      display: inline-flex;
      align-items: center;
      padding: 4px 10px;
      border-radius: 20px;
      font-size: 12px;
      font-weight: 600;
      background: rgba(255, 255, 255, 0.2);
      backdrop-filter: blur(4px);
    }}
    .cta-btn {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: #ffffff;
      color: #1e3a8a;
      padding: 12px 22px;
      border-radius: 10px;
      text-decoration: none;
      font-weight: 700;
      font-size: 14px;
      box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
      transition: all 0.2s ease;
    }}
    .cta-btn:hover {{
      transform: translateY(-2px);
      box-shadow: 0 6px 18px rgba(0, 0, 0, 0.2);
    }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      gap: 20px;
      margin-bottom: 24px;
    }}
    .kpi-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 22px;
      box-shadow: 0 2px 6px rgba(0, 0, 0, 0.02);
      position: relative;
      overflow: hidden;
    }}
    .kpi-card::before {{
      content: '';
      position: absolute;
      top: 0;
      left: 0;
      right: 0;
      height: 4px;
      background: var(--primary);
    }}
    .kpi-card.green::before {{ background: var(--success); }}
    .kpi-card.amber::before {{ background: var(--warning); }}
    .kpi-card.purple::before {{ background: #8b5cf6; }}
    .kpi-label {{
      font-size: 13px;
      color: var(--text-muted);
      font-weight: 600;
      text-transform: uppercase;
      margin-bottom: 8px;
    }}
    .kpi-value {{
      font-size: 32px;
      font-weight: 800;
      color: var(--text-main);
      display: flex;
      align-items: baseline;
      gap: 8px;
    }}
    .kpi-subtext {{
      font-size: 12px;
      color: var(--text-muted);
      margin-top: 6px;
    }}
    .kpi-badge {{
      font-size: 12px;
      padding: 2px 8px;
      border-radius: 12px;
      font-weight: 700;
      background: #dcfce7;
      color: #166534;
    }}
    .grid-2 {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(480px, 1fr));
      gap: 20px;
      margin-bottom: 24px;
    }}
    .chart-box {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 22px;
      box-shadow: 0 2px 6px rgba(0, 0, 0, 0.02);
    }}
    .chart-box h3 {{
      font-size: 16px;
      font-weight: 700;
      margin-bottom: 16px;
      display: flex;
      align-items: center;
      gap: 8px;
    }}
    .table-box {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 24px;
      box-shadow: 0 2px 6px rgba(0, 0, 0, 0.02);
      margin-bottom: 24px;
    }}
    .table-box h3 {{
      font-size: 17px;
      font-weight: 800;
      margin-bottom: 16px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
    }}
    .filter-bar {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      margin-bottom: 16px;
    }}
    .filter-btn {{
      padding: 6px 14px;
      border-radius: 8px;
      font-size: 13px;
      font-weight: 600;
      border: 1px solid var(--border);
      background: var(--surface);
      cursor: pointer;
      transition: all 0.15s ease;
    }}
    .filter-btn.active, .filter-btn:hover {{
      background: var(--primary);
      color: white;
      border-color: var(--primary);
    }}
    .search-input {{
      padding: 8px 14px;
      border-radius: 8px;
      border: 1px solid var(--border);
      font-size: 13px;
      min-width: 250px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
    }}
    th, td {{
      padding: 12px 14px;
      text-align: left;
      border-bottom: 1px solid var(--border);
    }}
    th {{
      background: #f8fafc;
      color: var(--text-muted);
      font-weight: 700;
      font-size: 12px;
      text-transform: uppercase;
    }}
    tr:hover {{
      background: #f1f5f9;
    }}
    .status-badge {{
      display: inline-block;
      padding: 3px 8px;
      border-radius: 6px;
      font-size: 11px;
      font-weight: 700;
    }}
    .status-badge.green {{ background: #dcfce7; color: #15803d; }}
    .status-badge.yellow {{ background: #fef3c7; color: #b45309; }}
    .status-badge.red {{ background: #fee2e2; color: #b91c1c; }}
    .status-badge.blue {{ background: #e0f2fe; color: #0369a1; }}
    .status-badge.purple {{ background: #f3e8ff; color: #7e22ce; }}
    .insight-card {{
      background: #f8fafc;
      border-left: 4px solid var(--primary);
      padding: 16px 20px;
      border-radius: 0 10px 10px 0;
      margin-top: 16px;
      font-size: 14px;
    }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div class="header-text">
        <h1>BÁO CÁO TỶ LỆ TƯƠNG TÁC FANPAGE MINH THƯ</h1>
        <p>Phân tích chỉ số khách nhắn tin lại sau tin nhắn thứ 2 | Thị trường Đồ Tâm Linh Ship Mỹ & Canada</p>
        <div class="header-badges">
          <span class="tag">Fanpage ID: 1339921195874511</span>
          <span class="tag">Mẫu: 327 hội thoại</span>
          <span class="tag">Cập nhật: 10/11/2026</span>
          <span class="tag">Pancake API Live Sync</span>
        </div>
      </div>
      <div>
        <a href="{gdoc_url}" target="_blank" class="cta-btn">
          📄 Mở Google Docs Online
        </a>
      </div>
    </header>

    <div class="kpi-grid">
      <div class="kpi-card green">
        <div class="kpi-label">Tương Tác Sau Tin 2 (Live T11)</div>
        <div class="kpi-value">91.7% <span class="kpi-badge">+60.0%</span></div>
        <div class="kpi-subtext">55 / 60 khách có phát sinh tin nhắn từ lượt thứ 3+</div>
      </div>
      <div class="kpi-card green">
        <div class="kpi-label">Khách Phản Hồi Vòng 2 (Re-engagement)</div>
        <div class="kpi-value">66.7% <span class="kpi-badge">+47.9%</span></div>
        <div class="kpi-subtext">40 / 60 khách gửi từ 2 tin nhắn trở lên (trò chuyện sâu)</div>
      </div>
      <div class="kpi-card amber">
        <div class="kpi-label">Tỷ Lệ Chốt Đơn / Để Lại SĐT & Địa Chỉ</div>
        <div class="kpi-value">38.3% <span class="kpi-badge">23 đơn</span></div>
        <div class="kpi-subtext">Trong nhóm tương tác lại sau tin 2, tỷ lệ chốt đạt 57.5%</div>
      </div>
      <div class="kpi-card purple">
        <div class="kpi-label">Tỷ Lệ Rơi Rụng Sau 1 Tin (Drop-off)</div>
        <div class="kpi-value">26.7% <span class="kpi-badge" style="background:#fee2e2;color:#b91c1c">-46.4%</span></div>
        <div class="kpi-subtext">Giảm sâu từ mức 73.1% nhờ ảnh chụp thật + bảo đảm nhận sách mới trả</div>
      </div>
    </div>

    <div class="grid-2">
      <div class="chart-box">
        <h3>📈 Tỷ Lệ Tương Tác Khách Nhắn Lại Qua 3 Giai Đoạn</h3>
        <canvas id="timelineChart" height="240"></canvas>
        <div class="insight-card">
          <strong>Nhận xét:</strong> Tỷ lệ khách nhắn lại vòng 2 tăng vọt từ <strong>18.8%</strong> (Tháng 10 - trực thủ công) lên <strong>53.0%</strong> (Cuối T10) và đạt <strong>66.7%</strong> (Tháng 11 với Bot AI trực đêm 24/7).
        </div>
      </div>

      <div class="chart-box">
        <h3>🎯 Phân Bổ Hành Vi Khách Hàng (60 Hội Thoại Live Tháng 11)</h3>
        <canvas id="behaviorChart" height="240"></canvas>
        <div class="insight-card">
          <strong>Cơ cấu:</strong> Tương tác sâu (66.7%) | Rơi rụng sau 1 câu hỏi giá (26.7%) | Ghost Lead bấm ad không nhắn (6.7%).
        </div>
      </div>
    </div>

    <div class="chart-box" style="margin-bottom: 24px;">
      <h3>💬 Top 7 Chủ Đề Khách Hàng Hỏi Nhiều Nhất Khi Nhắn Tin</h3>
      <canvas id="topicChart" height="150"></canvas>
    </div>

    <div class="table-box">
      <h3>
        <span>📋 Danh Sách Trích Xuất 60 Hội Thoại Gần Nhất (Pancake Live Sync)</span>
        <input type="text" id="searchInput" class="search-input" placeholder="🔍 Tìm theo tên khách, nhu cầu, tin nhắn..." onkeyup="filterTable()">
      </h3>

      <div class="filter-bar">
        <button class="filter-btn active" onclick="setFilter('all')">Tất cả (60)</button>
        <button class="filter-btn" onclick="setFilter('interacted')">Có tương tác sau tin 2 (55)</button>
        <button class="filter-btn" onclick="setFilter('engaged')">Tương tác sâu &gt;=2 tin (40)</button>
        <button class="filter-btn" onclick="setFilter('closed')">Đã chốt đơn (23)</button>
        <button class="filter-btn" onclick="setFilter('drop')">Rơi rụng sau 1 tin (16)</button>
        <button class="filter-btn" onclick="setFilter('ghost')">Ghost Lead (4)</button>
      </div>

      <div style="overflow-x: auto;">
        <table id="customerTable">
          <thead>
            <tr>
              <th>#</th>
              <th>Khách Hàng</th>
              <th>Thời Gian</th>
              <th>Tổng Tin</th>
              <th>Sau Tin 2</th>
              <th>Vòng 2 (&gt;=2 tin)</th>
              <th>Phân Loại</th>
              <th>Trạng Thái</th>
              <th>Câu Hỏi Ban Đầu</th>
            </tr>
          </thead>
          <tbody>
"""

for idx, r in enumerate(analyzed_live):
    t2_badge = '<span class="status-badge green">ĐẠT (Có)</span>' if r["interacted_msg3plus"] else '<span class="status-badge red">K.ĐẠT</span>'
    r2_badge = '<span class="status-badge green">Có (&gt;=2 tin)</span>' if r["interacted_2plus_cust"] else '<span class="status-badge yellow">Không (1 tin)</span>'
    
    beh_class = "green" if "Tương tác sâu" in r["behavior"] else ("red" if "Ghost" in r["behavior"] else "yellow")
    beh_badge = f'<span class="status-badge {beh_class}">{r["behavior"]}</span>'
    
    closed_badge = '<span class="status-badge purple">ĐÃ CHỐT ĐƠN</span>' if r["is_closed"] else '<span class="status-badge blue">Đang tư vấn</span>'
    
    # filter attributes
    is_t2 = "true" if r["interacted_msg3plus"] else "false"
    is_eng = "true" if r["interacted_2plus_cust"] else "false"
    is_cl = "true" if r["is_closed"] else "false"
    is_dr = "true" if r["cust_msg_count"] == 1 else "false"
    is_gh = "true" if r["cust_msg_count"] == 0 else "false"
    
    html_dashboard += f"""            <tr data-t2="{is_t2}" data-eng="{is_eng}" data-cl="{is_cl}" data-dr="{is_dr}" data-gh="{is_gh}">
              <td>{idx + 1}</td>
              <td><strong>{r['name']}</strong></td>
              <td>{r['updated']}</td>
              <td><strong>{r['msg_count']}</strong></td>
              <td>{t2_badge}</td>
              <td>{r2_badge}</td>
              <td>{beh_badge}</td>
              <td>{closed_badge}</td>
              <td style="color:#475569; max-width:280px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">{r['first_q']}</td>
            </tr>\n"""

html_dashboard += f"""          </tbody>
        </table>
      </div>
    </div>
  </div>

  <script>
    // Timeline Chart
    const ctxTimeline = document.getElementById('timelineChart').getContext('2d');
    new Chart(ctxTimeline, {{
      type: 'bar',
      data: {{
        labels: ['Giai Đoạn Đầu (T10)', 'Giai Đoạn Tối Ưu (Cuối T10)', 'Giai Đoạn Live (T11/2026)'],
        datasets: [
          {{
            label: 'Tương tác sau tin 2 (%)',
            data: [31.7, 92.0, 91.7],
            backgroundColor: '#3b82f6',
            borderRadius: 6
          }},
          {{
            label: 'Khách nhắn >= 2 tin (%)',
            data: [18.8, 53.0, 66.7],
            backgroundColor: '#10b981',
            borderRadius: 6
          }},
          {{
            label: 'Tỷ lệ chốt đơn (%)',
            data: [31.7, 72.0, 38.3],
            backgroundColor: '#8b5cf6',
            borderRadius: 6
          }}
        ]
      }},
      options: {{
        responsive: true,
        plugins: {{
          legend: {{ position: 'bottom' }}
        }},
        scales: {{
          y: {{ max: 100, ticks: {{ callback: v => v + '%' }} }}
        }}
      }}
    }});

    // Behavior Donut Chart
    const ctxBehavior = document.getElementById('behaviorChart').getContext('2d');
    new Chart(ctxBehavior, {{
      type: 'doughnut',
      data: {{
        labels: ['Tương tác sâu (>=2 tin)', 'Rơi rụng sau 1 tin', 'Ghost Lead (0 tin)'],
        datasets: [{{
          data: [40, 16, 4],
          backgroundColor: ['#10b981', '#f59e0b', '#ef4444'],
          hoverOffset: 6
        }}]
      }},
      options: {{
        responsive: true,
        plugins: {{
          legend: {{ position: 'bottom' }}
        }}
      }}
    }});

    // Topics Horizontal Bar Chart
    const ctxTopic = document.getElementById('topicChart').getContext('2d');
    new Chart(ctxTopic, {{
      type: 'bar',
      data: {{
        labels: [
          'Hỏi giá / Combo 75$',
          'Hỏi nụ trầm / Lư hương / Vòng',
          'Hỏi ship Mỹ / Thời gian giao',
          'Hỏi chữ mờ / Bút quà tặng',
          'Hỏi mua lẻ 1 cuốn / Lăng Nghiêm',
          'Đồng ý chốt gửi SĐT & Địa chỉ',
          'Hỏi thanh toán Zelle / PayPal'
        ],
        datasets: [{{
          label: 'Tỷ lệ % khách quan tâm',
          data: [97.5, 88.1, 77.5, 69.4, 57.5, 56.2, 28.1],
          backgroundColor: '#3b82f6',
          borderRadius: 6
        }}]
      }},
      options: {{
        indexAxis: 'y',
        responsive: true,
        plugins: {{
          legend: {{ display: false }}
        }},
        scales: {{
          x: {{ max: 100, ticks: {{ callback: v => v + '%' }} }}
        }}
      }}
    }});

    // Table Filter Logic
    let currentFilter = 'all';
    function setFilter(filterType) {{
      currentFilter = filterType;
      document.querySelectorAll('.filter-btn').forEach(btn => btn.classList.remove('active'));
      event.target.classList.add('active');
      applyTableFilters();
    }}

    function filterTable() {{
      applyTableFilters();
    }}

    function applyTableFilters() {{
      const query = document.getElementById('searchInput').value.toLowerCase();
      const rows = document.querySelectorAll('#customerTable tbody tr');

      rows.forEach(row => {{
        let matchFilter = true;
        if (currentFilter === 'interacted') matchFilter = (row.getAttribute('data-t2') === 'true');
        else if (currentFilter === 'engaged') matchFilter = (row.getAttribute('data-eng') === 'true');
        else if (currentFilter === 'closed') matchFilter = (row.getAttribute('data-cl') === 'true');
        else if (currentFilter === 'drop') matchFilter = (row.getAttribute('data-dr') === 'true');
        else if (currentFilter === 'ghost') matchFilter = (row.getAttribute('data-gh') === 'true');

        const textContent = row.textContent.toLowerCase();
        const matchSearch = textContent.includes(query);

        if (matchFilter && matchSearch) {{
          row.style.display = '';
        }} else {{
          row.style.display = 'none';
        }}
      }});
    }}
  </script>
</body>
</html>
"""

dashboard_file = Path("C:/Users/Admin/Desktop/Nova/dashboard/bao_cao_tuong_tac_minh_thu.html")
dashboard_file.write_text(html_dashboard, encoding="utf-8")
print(f"Generated Dashboard at: {dashboard_file} ({len(html_dashboard)} chars)")
