// 输液泵给药记录交叉核验系统 - Web 可视化脚本

// 全局数据存储
let pumpData = [];
let hisData = [];
let diffData = [];

// DOM 元素
const diffTypeFilter = document.getElementById('diffTypeFilter');
const severityFilter = document.getElementById('severityFilter');
const searchInput = document.getElementById('searchInput');
const exportCsvBtn = document.getElementById('exportCsvBtn');
const exportJsonBtn = document.getElementById('exportJsonBtn');
const pumpTableBody = document.getElementById('pumpTableBody');
const hisTableBody = document.getElementById('hisTableBody');
const diffTableBody = document.getElementById('diffTableBody');
const timeline = document.getElementById('timeline');

// 统计数据元素
const countA = document.getElementById('countA');
const countB = document.getElementById('countB');
const countC = document.getElementById('countC');
const countD = document.getElementById('countD');
const countTotal = document.getElementById('countTotal');

// 初始化
document.addEventListener('DOMContentLoaded', () => {
    loadSampleData();
    setupEventListeners();
});

// 设置事件监听器
function setupEventListeners() {
    diffTypeFilter.addEventListener('change', renderDiffTable);
    severityFilter.addEventListener('change', renderDiffTable);
    searchInput.addEventListener('input', renderDiffTable);
    exportCsvBtn.addEventListener('click', exportToCsv);
    exportJsonBtn.addEventListener('click', exportToJson);
}

// 加载示例数据（从 Python CLI 生成的 JSON 文件）
async function loadSampleData() {
    try {
        // 尝试从 data/samples/ 加载数据
        const pumpResponse = await fetch('../data/samples/pump_events.json');
        const hisResponse = await fetch('../data/samples/his_records.json');

        if (pumpResponse.ok && hisResponse.ok) {
            pumpData = await pumpResponse.json();
            hisData = await hisResponse.json();
        } else {
            // 使用模拟数据
            console.log('使用模拟数据');
            pumpData = generateMockPumpData();
            hisData = generateMockHisData();
        }
    } catch (error) {
        console.log('数据加载失败，使用模拟数据:', error);
        pumpData = generateMockPumpData();
        hisData = generateMockHisData();
    }

    // 生成模拟差异数据
    diffData = generateMockDiffData();

    renderAll();
}

// 渲染所有组件
function renderAll() {
    renderPumpTable();
    renderHisTable();
    renderDiffTable();
    updateStats();
    renderTimeline();
}

// 渲染泵记录表格
function renderPumpTable() {
    pumpTableBody.innerHTML = '';

    pumpData.forEach(record => {
        const tr = document.createElement('tr');
        tr.style.cursor = 'pointer';
        tr.innerHTML = `
            <td>${escapeHtml(record.pumpId || '')}</td>
            <td>${escapeHtml(record.patientId || '')}</td>
            <td>${escapeHtml(record.patientName || '')}</td>
            <td>${escapeHtml(record.bedNo || '')}</td>
            <td>${escapeHtml(record.drugName || '')}</td>
            <td>${formatDateTime(record.startTime)}</td>
            <td>${formatDateTime(record.endTime)}</td>
            <td>${record.actualVolume || 0}</td>
            <td>${getStatusBadge(record.status)}</td>
        `;
        tr.addEventListener('click', () => scrollToDiffRecord(record.patientId));
        tr.title = `点击跳转到患者 ${record.patientId} 的差异记录`;
        pumpTableBody.appendChild(tr);
    });
}

// 渲染 HIS 记录表格
function renderHisTable() {
    hisTableBody.innerHTML = '';

    hisData.forEach(record => {
        const tr = document.createElement('tr');
        tr.style.cursor = 'pointer';
        tr.innerHTML = `
            <td>${escapeHtml(record.orderId || '')}</td>
            <td>${escapeHtml(record.patientId || '')}</td>
            <td>${escapeHtml(record.patientName || '')}</td>
            <td>${escapeHtml(record.bedNo || '')}</td>
            <td>${escapeHtml(record.drugName || '')}</td>
            <td>${record.dose || 0}</td>
            <td>${formatDateTime(record.startTime)}</td>
            <td>${formatDateTime(record.endTime)}</td>
            <td>${getStatusBadge(record.execStatus)}</td>
        `;
        tr.addEventListener('click', () => scrollToDiffRecord(record.patientId));
        tr.title = `点击跳转到患者 ${record.patientId} 的差异记录`;
        hisTableBody.appendChild(tr);
    });
}

// 当前筛选后的差异数据（供导出使用）
let filteredDiffData = [];

// 渲染差异表格（带筛选功能）
function renderDiffTable() {
    const diffType = diffTypeFilter.value;
    const severity = severityFilter.value;
    const search = searchInput.value.toLowerCase();

    filteredDiffData = diffData;

    // 按差异类型筛选
    if (diffType !== 'all') {
        filteredDiffData = filteredDiffData.filter(d => d.diffType === diffType);
    }

    // 按严重级别筛选
    if (severity !== 'all') {
        filteredDiffData = filteredDiffData.filter(d => d.severity === severity);
    }

    // 按搜索词筛选（患者ID/床号/药品名/患者姓名）
    if (search) {
        filteredDiffData = filteredDiffData.filter(d =>
            (d.patientId && d.patientId.toLowerCase().includes(search)) ||
            (d.patientName && d.patientName.toLowerCase().includes(search)) ||
            (d.bedNo && d.bedNo.toLowerCase().includes(search)) ||
            (d.drugName && d.drugName.toLowerCase().includes(search))
        );
    }

    diffTableBody.innerHTML = '';

    filteredDiffData.forEach(record => {
        const tr = document.createElement('tr');
        tr.className = `diff-${record.diffType}`;
        tr.id = `diff-row-${record.patientId || record.patientId}`;
        tr.innerHTML = `
            <td><span class="diff-badge diff-type-${record.diffType}">${record.diffType}</span></td>
            <td>${escapeHtml(record.patientId || '')}</td>
            <td>${escapeHtml(record.patientName || '')}</td>
            <td>${escapeHtml(record.bedNo || '')}</td>
            <td>${escapeHtml(record.drugName || '')}</td>
            <td><span class="severity-${record.severity}">${getSeverityText(record.severity)}</span></td>
            <td>${escapeHtml(record.pumpInfo || '-')}</td>
            <td>${escapeHtml(record.hisInfo || '-')}</td>
            <td>${escapeHtml(record.details || '')}</td>
        `;
        diffTableBody.appendChild(tr);
    });
}

// 更新统计数据
function updateStats() {
    const stats = {
        A: diffData.filter(d => d.diffType === 'A').length,
        B: diffData.filter(d => d.diffType === 'B').length,
        C: diffData.filter(d => d.diffType === 'C').length,
        D: diffData.filter(d => d.diffType === 'D').length,
        total: diffData.length
    };

    countA.textContent = stats.A;
    countB.textContent = stats.B;
    countC.textContent = stats.C;
    countD.textContent = stats.D;
    countTotal.textContent = stats.total;
}

// 渲染时间线（使用甘特图组件）
function renderTimeline() {
    if (typeof TimelineRenderer !== 'undefined') {
        TimelineRenderer.init(pumpData, hisData, diffData);
    } else {
        // Fallback to simple render
        timeline.innerHTML = '';
        if (diffData.length === 0) {
            timeline.innerHTML = '<div class="no-data">暂无数据</div>';
            return;
        }
        diffData.slice(0, 20).forEach((diff, index) => {
            const event = document.createElement('div');
            event.className = `timeline-event timeline-diff`;
            const containerWidth = timeline.parentElement.clientWidth - 40;
            const left = (index * 50) % containerWidth;
            event.style.left = `${left}px`;
            event.style.top = `${30 + Math.floor(index / 10) * 40}px`;
            event.textContent = `${diff.diffType}: ${diff.patientId || '未知'}`;
            event.title = `${diff.diffType}类差异 - ${diff.details || ''}`;
            timeline.appendChild(event);
        });
    }
}

// 导出 CSV（当前筛选结果）
function exportToCsv() {
    const headers = ['差异类型', '患者ID', '患者姓名', '床号', '药品名', '严重级别', '泵记录', 'HIS记录', '差异详情'];
    const rows = filteredDiffData.map(d => [
        d.diffType,
        d.patientId || '',
        d.patientName || '',
        d.bedNo || '',
        d.drugName || '',
        d.severity,
        d.pumpInfo || '',
        d.hisInfo || '',
        d.details || ''
    ]);

    const csvContent = [headers, ...rows]
        .map(row => row.map(cell => `"${cell}"`).join(','))
        .join('\n');

    downloadFile(csvContent, 'diff_report.csv', 'text/csv');
}

// 导出 JSON（当前筛选结果）
function exportToJson() {
    const jsonContent = JSON.stringify(filteredDiffData, null, 2);
    downloadFile(jsonContent, 'diff_report.json', 'application/json');
}

// 辅助函数
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function formatDateTime(dateStr) {
    if (!dateStr) return '-';
    try {
        const date = new Date(dateStr);
        return date.toLocaleString('zh-CN');
    } catch {
        return dateStr;
    }
}

function getStatusBadge(status) {
    const statusMap = {
        'running': '<span class="badge badge-running">运行中</span>',
        'completed': '<span class="badge badge-completed">已完成</span>',
        'paused': '<span class="badge badge-paused">已暂停</span>',
        'stopped': '<span class="badge badge-stopped">已停止</span>',
        'executed': '<span class="badge badge-executed">已执行</span>',
        'cancelled': '<span class="badge badge-cancelled">已取消</span>'
    };
    return statusMap[status] || `<span class="badge">${status || '-'}</span>`;
}

function getSeverityText(severity) {
    const map = {
        'critical': '严重',
        'warning': '警告',
        'info': '提示'
    };
    return map[severity] || severity;
}

function downloadFile(content, filename, mimeType) {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
}

// 滚动到并高亮差异台账中对应的记录
function scrollToDiffRecord(patientId) {
    const diffSection = document.querySelector('.data-section:nth-of-type(4)');
    if (diffSection) {
        diffSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    // 清除之前的高亮
    document.querySelectorAll('.diff-highlight').forEach(el => {
        el.classList.remove('diff-highlight');
    });

    // 高亮匹配的记录
    const rows = diffTableBody.querySelectorAll('tr');
    rows.forEach(row => {
        const patientIdCell = row.cells[1]; // 患者ID在第2列
        if (patientIdCell && patientIdCell.textContent.trim() === patientId) {
            row.classList.add('diff-highlight');
            row.scrollIntoView({ behavior: 'smooth', block: 'center' });

            // 3秒后移除高亮
            setTimeout(() => {
                row.classList.remove('diff-highlight');
            }, 3000);
        }
    });
}

// 生成模拟泵数据
function generateMockPumpData() {
    return [
        {
            pumpId: 'P001',
            patientId: 'P10001',
            patientName: '王五',
            bedNo: '101-1',
            drugName: '氯化钠注射液',
            startTime: '2024-01-15T08:00:00',
            endTime: '2024-01-15T12:00:00',
            actualVolume: 500,
            status: 'completed'
        },
        {
            pumpId: 'P002',
            patientId: 'P10002',
            patientName: '张三',
            bedNo: '102-1',
            drugName: '葡萄糖注射液',
            startTime: '2024-01-15T09:00:00',
            endTime: '2024-01-15T11:00:00',
            actualVolume: 250,
            status: 'completed'
        }
    ];
}

// 生成模拟 HIS 数据
function generateMockHisData() {
    return [
        {
            orderId: 'O001',
            patientId: 'P10001',
            patientName: '王五',
            bedNo: '101-1',
            drugName: '氯化钠注射液',
            dose: 500,
            startTime: '2024-01-15T08:00:00',
            endTime: '2024-01-15T12:00:00',
            execStatus: 'executed'
        },
        {
            orderId: 'O002',
            patientId: 'P10003',
            patientName: '李四',
            bedNo: '103-1',
            drugName: '葡萄糖注射液',
            dose: 300,
            startTime: '2024-01-15T10:00:00',
            endTime: '2024-01-15T14:00:00',
            execStatus: 'executed'
        }
    ];
}

// 生成模拟差异数据
function generateMockDiffData() {
    return [
        {
            diffType: 'A',
            patientId: 'P10002',
            patientName: '张三',
            bedNo: '102-1',
            drugName: '葡萄糖注射液',
            severity: 'critical',
            pumpInfo: '泵P002: 08:00-10:00, 250ml',
            hisInfo: '-',
            details: '泵有记录但HIS无记账'
        },
        {
            diffType: 'B',
            patientId: 'P10003',
            patientName: '李四',
            bedNo: '103-1',
            drugName: '葡萄糖注射液',
            severity: 'warning',
            pumpInfo: '-',
            hisInfo: 'HIS有记账但泵无记录',
            details: 'HIS已记账但泵无匹配记录'
        },
        {
            diffType: 'C',
            patientId: 'P10001',
            patientName: '王五',
            bedNo: '101-1',
            drugName: '氯化钠注射液',
            severity: 'critical',
            pumpInfo: '泵记录: 500ml',
            hisInfo: 'HIS记录: 480ml',
            details: '剂量不一致，差值20ml'
        },
        {
            diffType: 'D',
            patientId: 'P10004',
            patientName: '赵六',
            bedNo: '104-1',
            drugName: '氯化钾注射液',
            severity: 'info',
            pumpInfo: '泵记录: 09:00开始',
            hisInfo: 'HIS记录: 09:20开始',
            details: '时间差20分钟，超过15分钟阈值'
        }
    ];
}
