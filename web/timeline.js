/**
 * 输液泵给药记录交叉核验系统 - 甘特图式时间线可视化
 * Gantt-style Timeline Visualization for Infusion Pump Verification
 */

// Timeline state
const state = {
    pumpData: [],
    hisData: [],
    diffData: [],
    zoomLevel: 1,        // 1x to 4x
    panOffset: 0,        // pixels
    isDragging: false,
    dragStartX: 0,
    dragStartPan: 0,
    containerWidth: 0,
    timeRange: { start: null, end: null },
    ROW_HEIGHT: 40,
    PUMP_ROW: 0,
    HIS_ROW: 1,
    DIFF_ROW: 2
};

// Initialize timeline
function initTimeline(pumpData, hisData, diffData) {
    state.pumpData = pumpData || [];
    state.hisData = hisData || [];
    state.diffData = diffData || [];

    calculateTimeRange();
    renderTimeline();
    setupTimelineEvents();
}

// Calculate the overall time range from all data
function calculateTimeRange() {
    const allTimes = [];

    state.pumpData.forEach(p => {
        if (p.start_time) allTimes.push(new Date(p.start_time));
        if (p.end_time) allTimes.push(new Date(p.end_time));
        // Include pause events
        if (p.pause_events) {
            p.pause_events.forEach(pe => {
                if (pe.time) allTimes.push(new Date(pe.time));
                if (pe.resume_time) allTimes.push(new Date(pe.resume_time));
            });
        }
    });

    state.hisData.forEach(h => {
        if (h.start_time) allTimes.push(new Date(h.start_time));
        if (h.end_time) allTimes.push(new Date(h.end_time));
    });

    if (allTimes.length === 0) {
        // Default to 24 hours from now
        const now = new Date();
        state.timeRange.start = new Date(now.getTime() - 12 * 60 * 60 * 1000);
        state.timeRange.end = new Date(now.getTime() + 12 * 60 * 60 * 1000);
    } else {
        const minTime = new Date(Math.min(...allTimes));
        const maxTime = new Date(Math.max(...allTimes));
        // Add padding (12 hours on each side)
        const padding = 12 * 60 * 60 * 1000;
        state.timeRange.start = new Date(minTime.getTime() - padding);
        state.timeRange.end = new Date(maxTime.getTime() + padding);
    }
}

// Render the complete timeline
function renderTimeline() {
    const container = document.getElementById('timeline');
    if (!container) return;

    const parent = container.parentElement;
    state.containerWidth = parent.clientWidth - 40;

    // Clear container
    container.innerHTML = '';
    container.style.position = 'relative';
    container.style.width = `${state.containerWidth * state.zoomLevel}px`;
    container.style.minHeight = '300px';
    container.style.background = '#f8f9fa';
    container.style.borderRadius = '8px';
    container.style.overflow = 'hidden';

    // Render header with time axis
    renderTimeAxis(container);

    // Render rows
    renderPumpRow(container);
    renderHisRow(container);
    renderDiffMarkers(container);

    // Render legend
    renderLegend(container);
}

// Render time axis
function renderTimeAxis(container) {
    const axisHeight = 40;
    const axis = document.createElement('div');
    axis.style.cssText = `
        position: sticky;
        top: 0;
        height: ${axisHeight}px;
        background: #fff;
        border-bottom: 2px solid #dee2e6;
        z-index: 10;
        display: flex;
        align-items: flex-end;
    `;

    const totalMs = state.timeRange.end.getTime() - state.timeRange.start.getTime();
    const hourMs = 60 * 60 * 1000;
    const totalHours = totalMs / hourMs;

    // Determine tick interval based on zoom
    let tickIntervalHours = 2;
    if (state.zoomLevel >= 2) tickIntervalHours = 1;
    if (state.zoomLevel >= 3) tickIntervalHours = 0.5;
    if (state.zoomLevel <= 0.5) tickIntervalHours = 4;

    const pixelsPerHour = (state.containerWidth * state.zoomLevel) / totalHours;

    // Create time labels
    let currentTime = new Date(state.timeRange.start);
    currentTime.setMinutes(0, 0, 0);

    while (currentTime <= state.timeRange.end) {
        const hour = currentTime.getHours();
        // Only show labels during reasonable hours (0-24)
        if (hour % tickIntervalHours === 0) {
            const offset = (currentTime.getTime() - state.timeRange.start.getTime()) / hourMs * pixelsPerHour;
            const label = document.createElement('div');
            label.style.cssText = `
                position: absolute;
                left: ${offset}px;
                bottom: 5px;
                font-size: 11px;
                color: #666;
                white-space: nowrap;
                transform: translateX(-50%);
            `;
            label.textContent = formatTimeLabel(currentTime);
            axis.appendChild(label);

            // Hour line
            const line = document.createElement('div');
            line.style.cssText = `
                position: absolute;
                left: ${offset}px;
                bottom: 0;
                width: 1px;
                height: 8px;
                background: #dee2e6;
            `;
            axis.appendChild(line);
        }
        currentTime = new Date(currentTime.getTime() + hourMs * tickIntervalHours);
    }

    // Date label
    const dateLabel = document.createElement('div');
    dateLabel.style.cssText = `
        position: absolute;
        left: 10px;
        top: 5px;
        font-size: 12px;
        font-weight: 600;
        color: #333;
    `;
    dateLabel.textContent = formatDateLabel(state.timeRange.start);
    axis.appendChild(dateLabel);

    container.appendChild(axis);
}

// Render pump events row
function renderPumpRow(container) {
    const rowY = state.ROW_HEIGHT + 40; // After axis
    const rowHeight = state.ROW_HEIGHT * 2;

    const rowBg = document.createElement('div');
    rowBg.style.cssText = `
        position: absolute;
        left: 0;
        top: ${rowY}px;
        width: 100%;
        height: ${rowHeight}px;
        background: linear-gradient(to right,
            rgba(102, 126, 234, 0.05) 0%,
            rgba(102, 126, 234, 0.05) 100%);
        border-bottom: 1px solid #dee2e6;
    `;
    container.appendChild(rowBg);

    // Row label
    const label = document.createElement('div');
    label.style.cssText = `
        position: absolute;
        left: 5px;
        top: ${rowY + rowHeight/2 - 10}px;
        font-size: 12px;
        font-weight: 600;
        color: #667eea;
        writing-mode: horizontal-tb;
        background: rgba(102, 126, 234, 0.1);
        padding: 2px 8px;
        border-radius: 4px;
    `;
    label.textContent = '输液泵记录';
    container.appendChild(label);

    // Render each pump event
    state.pumpData.forEach((pump, index) => {
        const bar = createPumpBar(pump, rowY, rowHeight, index);
        container.appendChild(bar);
    });
}

// Create a pump event bar
function createPumpBar(pump, rowY, rowHeight, index) {
    const startTime = new Date(pump.start_time);
    const endTime = new Date(pump.end_time);

    const { left, width } = calculateBarPosition(startTime, endTime);

    const hasPause = pump.pause_events && pump.pause_events.length > 0;
    const hasRateChange = pump.rate_change_events && pump.rate_change_events.length > 0;

    const bar = document.createElement('div');
    bar.className = 'timeline-bar timeline-pump';
    bar.style.cssText = `
        position: absolute;
        left: ${left}px;
        top: ${rowY + 10}px;
        width: ${Math.max(width, 20)}px;
        height: ${rowHeight - 20}px;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        border-radius: 6px;
        cursor: pointer;
        display: flex;
        align-items: center;
        justify-content: center;
        color: white;
        font-size: 11px;
        overflow: hidden;
        transition: transform 0.2s, box-shadow 0.2s;
        z-index: 5;
    `;

    const info = document.createElement('div');
    info.style.cssText = `
        text-align: center;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
        padding: 0 5px;
    `;
    info.textContent = `${pump.medication_name || '未知'} ${formatDuration(startTime, endTime)}`;
    bar.appendChild(info);

    // Pause indicator (orange segment)
    if (hasPause) {
        const pauseOverlay = document.createElement('div');
        pauseOverlay.style.cssText = `
            position: absolute;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            background: repeating-linear-gradient(
                45deg,
                transparent,
                transparent 5px,
                rgba(255, 193, 7, 0.4) 5px,
                rgba(255, 193, 7, 0.4) 10px
            );
            pointer-events: none;
        `;
        bar.appendChild(pauseOverlay);
    }

    // Tooltip
    bar.title = generatePumpTooltip(pump);

    bar.addEventListener('mouseenter', () => {
        bar.style.transform = 'scale(1.02)';
        bar.style.boxShadow = '0 4px 12px rgba(0,0,0,0.3)';
        showTooltip(bar, generatePumpTooltip(pump));
    });

    bar.addEventListener('mouseleave', () => {
        bar.style.transform = 'scale(1)';
        bar.style.boxShadow = 'none';
        hideTooltip();
    });

    bar.addEventListener('click', () => {
        highlightRelatedRecords(pump.patient_id);
    });

    return bar;
}

// Render HIS records row
function renderHisRow(container) {
    const rowY = state.ROW_HEIGHT * 3 + 40;
    const rowHeight = state.ROW_HEIGHT * 2;

    const rowBg = document.createElement('div');
    rowBg.style.cssText = `
        position: absolute;
        left: 0;
        top: ${rowY}px;
        width: 100%;
        height: ${rowHeight}px;
        background: linear-gradient(to right,
            rgba(40, 167, 69, 0.05) 0%,
            rgba(40, 167, 69, 0.05) 100%);
        border-bottom: 1px solid #dee2e6;
    `;
    container.appendChild(rowBg);

    // Row label
    const label = document.createElement('div');
    label.style.cssText = `
        position: absolute;
        left: 5px;
        top: ${rowY + rowHeight/2 - 10}px;
        font-size: 12px;
        font-weight: 600;
        color: #28a745;
        background: rgba(40, 167, 69, 0.1);
        padding: 2px 8px;
        border-radius: 4px;
    `;
    label.textContent = 'HIS记录';
    container.appendChild(label);

    // Render each HIS record
    state.hisData.forEach((his, index) => {
        const bar = createHisBar(his, rowY, rowHeight, index);
        container.appendChild(bar);
    });
}

// Create HIS record bar
function createHisBar(his, rowY, rowHeight, index) {
    const startTime = new Date(his.start_time);
    const endTime = new Date(his.end_time);

    const { left, width } = calculateBarPosition(startTime, endTime);

    const bar = document.createElement('div');
    bar.className = 'timeline-bar timeline-his';
    bar.style.cssText = `
        position: absolute;
        left: ${left}px;
        top: ${rowY + 10}px;
        width: ${Math.max(width, 20)}px;
        height: ${rowHeight - 20}px;
        background: linear-gradient(135deg, #28a745 0%, #20c997 100%);
        border-radius: 6px;
        cursor: pointer;
        display: flex;
        align-items: center;
        justify-content: center;
        color: white;
        font-size: 11px;
        overflow: hidden;
        transition: transform 0.2s, box-shadow 0.2s;
        z-index: 5;
    `;

    const info = document.createElement('div');
    info.style.cssText = `
        text-align: center;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
        padding: 0 5px;
    `;
    info.textContent = `${his.medication_name || '未知'} ${his.dosage || 0}${his.dosage_unit || 'ml'}`;
    bar.appendChild(info);

    bar.title = generateHisTooltip(his);

    bar.addEventListener('mouseenter', () => {
        bar.style.transform = 'scale(1.02)';
        bar.style.boxShadow = '0 4px 12px rgba(0,0,0,0.3)';
        showTooltip(bar, generateHisTooltip(his));
    });

    bar.addEventListener('mouseleave', () => {
        bar.style.transform = 'scale(1)';
        bar.style.boxShadow = 'none';
        hideTooltip();
    });

    bar.addEventListener('click', () => {
        highlightRelatedRecords(his.patient_id);
    });

    return bar;
}

// Render difference markers
function renderDiffMarkers(container) {
    if (!state.diffData || state.diffData.length === 0) return;

    const rowY = state.ROW_HEIGHT * 5 + 40;
    const rowHeight = state.ROW_HEIGHT;

    // Row label
    const label = document.createElement('div');
    label.style.cssText = `
        position: absolute;
        left: 5px;
        top: ${rowY + rowHeight/2 - 10}px;
        font-size: 12px;
        font-weight: 600;
        color: #dc3545;
        background: rgba(220, 53, 69, 0.1);
        padding: 2px 8px;
        border-radius: 4px;
    `;
    label.textContent = '差异标记';
    container.appendChild(label);

    state.diffData.forEach((diff, index) => {
        // For A type (pump has but HIS doesn't) and C/D type, mark at pump row level
        // For B type (HIS has but pump doesn't) and C/D type, mark at HIS row level
        if (diff.diffType === 'A' || diff.diffType === 'C' || diff.diffType === 'D') {
            const marker = createDiffMarker(diff, state.ROW_HEIGHT + 40, index);
            container.appendChild(marker);
        }
        if (diff.diffType === 'B' || diff.diffType === 'C' || diff.diffType === 'D') {
            const marker = createDiffMarker(diff, state.ROW_HEIGHT * 3 + 40, index);
            container.appendChild(marker);
        }
    });
}

// Create difference marker
function createDiffMarker(diff, rowY, index) {
    // Find the time to mark (use pump or HIS start time depending on diff type)
    let markTime;
    if (diff.pumpInfo && diff.pumpInfo !== '-') {
        // Try to extract time from pump info
        const timeMatch = diff.pumpInfo.match(/\d{2}:\d{2}/);
        if (timeMatch) {
            // Use a reference date to parse time
            const today = new Date();
            today.setHours(parseInt(timeMatch[0].split(':')[0]));
            today.setMinutes(parseInt(timeMatch[0].split(':')[1]));
            markTime = today;
        }
    }
    if (!markTime && diff.hisInfo && diff.hisInfo !== '-') {
        const timeMatch = diff.hisInfo.match(/\d{2}:\d{2}/);
        if (timeMatch) {
            const today = new Date();
            today.setHours(parseInt(timeMatch[0].split(':')[0]));
            today.setMinutes(parseInt(timeMatch[0].split(':')[1]));
            markTime = today;
        }
    }
    if (!markTime) {
        markTime = new Date();
    }

    const { left } = calculateBarPosition(markTime, markTime);

    const marker = document.createElement('div');
    marker.style.cssText = `
        position: absolute;
        left: ${left - 1}px;
        top: ${rowY}px;
        width: 3px;
        height: ${state.ROW_HEIGHT * 2 + 10}px;
        background: #dc3545;
        z-index: 20;
        cursor: pointer;
    `;

    // Diff type badge
    const badge = document.createElement('div');
    badge.style.cssText = `
        position: absolute;
        left: ${left - 15}px;
        top: -5px;
        width: 30px;
        height: 20px;
        background: #dc3545;
        color: white;
        border-radius: 10px;
        font-size: 10px;
        font-weight: 600;
        display: flex;
        align-items: center;
        justify-content: center;
    `;
    badge.textContent = diff.diffType;
    marker.appendChild(badge);

    marker.title = `${diff.diffType}类差异: ${diff.details || ''}`;

    marker.addEventListener('mouseenter', () => {
        showTooltip(marker, `${diff.diffType}类差异\n${diff.patientId || ''} ${diff.bedNo || ''}\n${diff.details || ''}`);
    });

    marker.addEventListener('mouseleave', hideTooltip);

    return marker;
}

// Render legend
function renderLegend(container) {
    const legend = document.createElement('div');
    legend.style.cssText = `
        position: relative;
        padding: 15px;
        display: flex;
        gap: 20px;
        flex-wrap: wrap;
        border-top: 1px solid #dee2e6;
        margin-top: 10px;
    `;

    const items = [
        { color: '#667eea', label: '输液泵记录（运行中）' },
        { color: '#ffc107', label: '输液泵（暂停中）' },
        { color: '#28a745', label: 'HIS记录' },
        { color: '#dc3545', label: '差异标记' }
    ];

    items.forEach(item => {
        const itemDiv = document.createElement('div');
        itemDiv.style.cssText = `
            display: flex;
            align-items: center;
            gap: 6px;
            font-size: 12px;
            color: #555;
        `;

        const colorBox = document.createElement('div');
        colorBox.style.cssText = `
            width: 16px;
            height: 16px;
            background: ${item.color};
            border-radius: 4px;
        `;

        itemDiv.appendChild(colorBox);
        itemDiv.appendChild(document.createTextNode(item.label));
        legend.appendChild(itemDiv);
    });

    container.appendChild(legend);
}

// Calculate bar position based on time
function calculateBarPosition(startTime, endTime) {
    const totalMs = state.timeRange.end.getTime() - state.timeRange.start.getTime();
    const startMs = startTime.getTime() - state.timeRange.start.getTime();
    const durationMs = endTime.getTime() - startTime.getTime();

    const pixelsPerMs = (state.containerWidth * state.zoomLevel) / totalMs;

    const left = Math.max(0, startMs * pixelsPerMs);
    const width = Math.max(10, durationMs * pixelsPerMs);

    return { left, width };
}

// Format time label for axis
function formatTimeLabel(date) {
    const hours = date.getHours().toString().padStart(2, '0');
    const minutes = date.getMinutes().toString().padStart(2, '0');
    return `${hours}:${minutes}`;
}

// Format date label
function formatDateLabel(date) {
    const month = date.getMonth() + 1;
    const day = date.getDate();
    return `${month}月${day}日`;
}

// Format duration
function formatDuration(start, end) {
    const diffMs = end.getTime() - start.getTime();
    const hours = Math.floor(diffMs / (60 * 60 * 1000));
    const minutes = Math.floor((diffMs % (60 * 60 * 1000)) / (60 * 1000));

    if (hours > 0) {
        return `${hours}h${minutes}m`;
    }
    return `${minutes}m`;
}

// Generate pump tooltip content
function generatePumpTooltip(pump) {
    let content = `<strong>输液泵记录</strong><br>`;
    content += `泵ID: ${pump.pump_id || '-'}<br>`;
    content += `患者: ${pump.patient_name || pump.patient_id || '-'}<br>`;
    content += `床号: ${pump.bed_id || '-'}<br>`;
    content += `药品: ${pump.medication_name || '-'}<br>`;
    content += `开始: ${formatDateTime(pump.start_time)}<br>`;
    content += `结束: ${formatDateTime(pump.end_time)}<br>`;
    content += `实际量: ${pump.actual_infused_volume || 0}ml<br>`;

    if (pump.pause_events && pump.pause_events.length > 0) {
        content += `<br><strong>暂停记录:</strong><br>`;
        pump.pause_events.forEach(pe => {
            content += `${formatDateTime(pe.time)} - ${pe.reason || '未知'}<br>`;
        });
    }

    if (pump.rate_change_events && pump.rate_change_events.length > 0) {
        content += `<br><strong>速率变化:</strong><br>`;
        pump.rate_change_events.forEach(rc => {
            content += `${formatDateTime(rc.time)}: ${rc.old_rate} → ${rc.new_rate}<br>`;
        });
    }

    return content;
}

// Generate HIS tooltip content
function generateHisTooltip(his) {
    let content = `<strong>HIS记录</strong><br>`;
    content += `医嘱ID: ${his.order_id || '-'}<br>`;
    content += `患者: ${his.patient_name || his.patient_id || '-'}<br>`;
    content += `床号: ${his.bed_id || '-'}<br>`;
    content += `药品: ${his.medication_name || '-'}<br>`;
    content += `剂量: ${his.dosage || 0}${his.dosage_unit || 'ml'}<br>`;
    content += `途径: ${his.route || '-'}<br>`;
    content += `开始: ${formatDateTime(his.start_time)}<br>`;
    content += `结束: ${formatDateTime(his.end_time)}<br>`;
    content += `执行人: ${his.nurse_name || '-'}<br>`;
    content += `状态: ${his.execution_status || '-'}`;

    return content;
}

// Format datetime for display
function formatDateTime(dateStr) {
    if (!dateStr) return '-';
    try {
        const date = new Date(dateStr);
        return date.toLocaleString('zh-CN', {
            month: '2-digit',
            day: '2-digit',
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit'
        });
    } catch {
        return dateStr;
    }
}

// Show tooltip
function showTooltip(element, content) {
    hideTooltip(); // Remove any existing tooltip

    const tooltip = document.createElement('div');
    tooltip.id = 'timeline-tooltip';
    tooltip.style.cssText = `
        position: fixed;
        background: rgba(0, 0, 0, 0.85);
        color: white;
        padding: 10px 14px;
        border-radius: 6px;
        font-size: 12px;
        line-height: 1.5;
        z-index: 10000;
        pointer-events: none;
        max-width: 300px;
        white-space: pre-line;
    `;
    tooltip.innerHTML = content;

    document.body.appendChild(tooltip);

    // Position tooltip near element
    const rect = element.getBoundingClientRect();
    tooltip.style.left = `${rect.left}px`;
    tooltip.style.top = `${rect.bottom + 10}px`;
}

// Hide tooltip
function hideTooltip() {
    const existing = document.getElementById('timeline-tooltip');
    if (existing) {
        existing.remove();
    }
}

// Highlight related records - scroll to and highlight diff table entry
function highlightRelatedRecords(patientId) {
    const diffSection = document.querySelector('.data-section:nth-of-type(4)');
    if (diffSection) {
        diffSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    // Clear previous highlights
    document.querySelectorAll('.diff-highlight').forEach(el => {
        el.classList.remove('diff-highlight');
    });

    // Highlight matching diff rows
    const diffTableBody = document.getElementById('diffTableBody');
    if (!diffTableBody) return;

    const rows = diffTableBody.querySelectorAll('tr');
    rows.forEach(row => {
        const patientIdCell = row.cells[1]; // Patient ID is 2nd column
        if (patientIdCell && patientIdCell.textContent.trim() === patientId) {
            row.classList.add('diff-highlight');
            row.scrollIntoView({ behavior: 'smooth', block: 'center' });

            // Remove highlight after 3 seconds
            setTimeout(() => {
                row.classList.remove('diff-highlight');
            }, 3000);
        }
    });
}

// Setup timeline events (zoom, pan)
function setupTimelineEvents() {
    const container = document.getElementById('timeline');
    if (!container) return;

    // Mouse wheel for zoom
    container.addEventListener('wheel', (e) => {
        if (e.ctrlKey) {
            e.preventDefault();
            const delta = e.deltaY > 0 ? -0.1 : 0.1;
            state.zoomLevel = Math.max(0.5, Math.min(4, state.zoomLevel + delta));
            renderTimeline();
        }
    });

    // Pan functionality
    let isDragging = false;
    let startX = 0;
    let startPan = 0;

    container.addEventListener('mousedown', (e) => {
        if (e.target === container || e.target.classList.contains('timeline-bar')) return;
        isDragging = true;
        startX = e.clientX;
        startPan = state.panOffset;
        container.style.cursor = 'grabbing';
    });

    document.addEventListener('mousemove', (e) => {
        if (!isDragging) return;
        const delta = e.clientX - startX;
        state.panOffset = Math.max(-state.containerWidth * (state.zoomLevel - 1),
                                   Math.min(0, startPan + delta));
        container.style.transform = `translateX(${state.panOffset}px)`;
    });

    document.addEventListener('mouseup', () => {
        if (isDragging) {
            isDragging = false;
            container.style.cursor = 'default';
        }
    });

    // Touch support for mobile
    let touchStartX = 0;
    let touchStartPan = 0;

    container.addEventListener('touchstart', (e) => {
        if (e.touches.length === 1) {
            touchStartX = e.touches[0].clientX;
            touchStartPan = state.panOffset;
        }
    });

    container.addEventListener('touchmove', (e) => {
        if (e.touches.length === 1) {
            const delta = e.touches[0].clientX - touchStartX;
            state.panOffset = Math.max(-state.containerWidth * (state.zoomLevel - 1),
                                       Math.min(0, touchStartPan + delta));
            container.style.transform = `translateX(${state.panOffset}px)`;
        }
    });
}

// Zoom controls
function zoomIn() {
    state.zoomLevel = Math.min(4, state.zoomLevel + 0.5);
    renderTimeline();
}

function zoomOut() {
    state.zoomLevel = Math.max(0.5, state.zoomLevel - 0.5);
    renderTimeline();
}

function resetZoom() {
    state.zoomLevel = 1;
    state.panOffset = 0;
    renderTimeline();
}

// Export for use in app.js
window.TimelineRenderer = {
    init: initTimeline,
    zoomIn,
    zoomOut,
    resetZoom
};