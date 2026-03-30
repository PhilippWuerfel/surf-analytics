/**
 * Condition distribution charts for spot detail Insights tab.
 * Uses Plotly.js for stacked histograms, polar bar charts (wind rose),
 * and scatter plots. Merges sessions + spot checks, colored by rating.
 *
 * Expects a JSON script tag with id="chart-data" containing chart data from server.
 * Lazy-initializes when Insights tab becomes visible.
 */

// All colors from centralized WC global (chart-colors.js)
// Best-range colors: swell=blue, wind=teal
// Rating bucket colors: color-blind friendly purple-grey-green

const PLOTLY_CONFIG = {
    displayModeBar: false,
    responsive: true,
};

const BASE_LAYOUT = {
    paper_bgcolor: 'transparent',
    plot_bgcolor: 'transparent',
    margin: { t: 10, r: 20, b: 40, l: 45 },
    font: { family: 'Inter, system-ui, sans-serif', size: 12, color: '#374151' },
};

const LEGEND_DEFAULTS = {
    orientation: 'h',
    yanchor: 'bottom',
    y: 1.02,
    xanchor: 'center',
    x: 0.5,
    font: { size: 11 },
};


function _ratingColor(rating, isFavorite) {
    if (isFavorite) return WC.ratingFavorite;
    if (rating >= 4) return WC.ratingGood;
    if (rating === 3) return WC.ratingNeutral;
    if (rating >= 1) return WC.ratingPoor;
    return WC.ratingUnrated;
}


function createHistogram(elementId, data, bestLine, bestFill) {
    if (!data) return;
    const el = document.getElementById(elementId);
    if (!el) return;

    const traces = [];
    const c = data.counts;
    const borderColor = '#6b7280';  // gray-500

    // Stacked bars: unrated (bottom) → poor → neutral → good → favorite (top)
    const buckets = [
        { key: 'unrated', color: WC.ratingUnrated },
        { key: 'poor', color: WC.ratingPoor },
        { key: 'neutral', color: WC.ratingNeutral },
        { key: 'good', color: WC.ratingGood },
        { key: 'favorite', color: WC.ratingFavorite },
    ];

    for (const b of buckets) {
        if (!c[b.key] || !c[b.key].some(v => v > 0)) continue;
        traces.push({
            x: data.bin_centers,
            y: c[b.key],
            type: 'bar',
            name: b.key,
            showlegend: false,
            marker: { color: b.color, line: { color: borderColor, width: 0.5 } },
            hoverinfo: 'none',
        });
    }

    // Best range shapes
    const shapes = [];
    if (data.best_min != null) {
        shapes.push({
            type: 'line',
            x0: data.best_min, x1: data.best_min,
            y0: 0, y1: 1, yref: 'paper',
            line: { color: bestLine, width: 2, dash: 'dash' },
        });
    }
    if (data.best_max != null) {
        shapes.push({
            type: 'line',
            x0: data.best_max, x1: data.best_max,
            y0: 0, y1: 1, yref: 'paper',
            line: { color: bestLine, width: 2, dash: 'dash' },
        });
    }
    if (data.best_min != null && data.best_max != null) {
        shapes.push({
            type: 'rect',
            x0: data.best_min, x1: data.best_max,
            y0: 0, y1: 1, yref: 'paper',
            fillcolor: bestFill,
            line: { width: 0 },
        });
        traces.push({
            x: [null], y: [null],
            type: 'scatter', mode: 'lines',
            name: 'Best range',
            line: { color: bestLine, width: 2, dash: 'dash' },
            showlegend: true,
        });
    }

    const layout = {
        ...BASE_LAYOUT,
        barmode: 'stack',
        showlegend: true,
        legend: LEGEND_DEFAULTS,
        xaxis: {
            title: { text: data.unit, font: { size: 11 } },
            tickangle: -45,
            tickfont: { size: 10 },
            ...(data.tick_vals ? { tickvals: data.tick_vals, ticktext: data.tick_text } : {}),
        },
        yaxis: {
            title: { text: 'Count', font: { size: 11 } },
            tickfont: { size: 10 },
        },
        shapes: shapes,
    };

    Plotly.newPlot(el, traces, layout, PLOTLY_CONFIG);
}


function createPolarChart(elementId, data, bestLine, bestFill) {
    if (!data) return;
    const el = document.getElementById(elementId);
    if (!el) return;

    const numSectors = data.angles.length;
    const sectorWidth = 360 / numSectors;
    const widthArr = Array(numSectors).fill(sectorWidth);
    const borderColor = '#6b7280';  // gray-500

    const traces = [];
    const c = data.counts;

    // Stacked barpolar: unrated (bottom) → poor → neutral → good → favorite (top)
    const buckets = [
        { key: 'unrated', color: WC.ratingUnrated },
        { key: 'poor', color: WC.ratingPoor },
        { key: 'neutral', color: WC.ratingNeutral },
        { key: 'good', color: WC.ratingGood },
        { key: 'favorite', color: WC.ratingFavorite },
    ];

    for (const b of buckets) {
        if (!c[b.key] || !c[b.key].some(v => v > 0)) continue;
        traces.push({
            type: 'barpolar',
            r: c[b.key],
            theta: data.angles,
            name: b.key,
            showlegend: false,
            marker: {
                color: b.color,
                line: { color: borderColor, width: 0.5 },
            },
            width: widthArr,
            hoverinfo: 'none',
        });
    }

    // Best range arc
    if (data.best_min != null && data.best_max != null) {
        const allKeys = ['favorite', 'good', 'neutral', 'poor', 'unrated'];
        const totalPerSector = data.angles.map((_, i) =>
            allKeys.reduce((sum, key) => sum + (c[key]?.[i] || 0), 0)
        );
        const maxCount = Math.max(...totalPerSector);
        const arcTrace = _buildArcTrace(data.best_min, data.best_max,
            maxCount * 1.15, bestFill, bestLine);
        traces.push(arcTrace);
    }

    const layout = {
        ...BASE_LAYOUT,
        margin: { t: 60, r: 40, b: 40, l: 40 },
        barmode: 'stack',
        showlegend: true,
        legend: {
            ...LEGEND_DEFAULTS,
            y: 1.08,
        },
        polar: {
            angularaxis: {
                direction: 'clockwise',
                rotation: 90,
                tickmode: 'array',
                tickvals: [0, 45, 90, 135, 180, 225, 270, 315],
                ticktext: ['N', '45\u00B0', 'E', '135\u00B0',
                           'S', '225\u00B0', 'W', '315\u00B0'],
                tickfont: { size: 10 },
            },
            radialaxis: {
                tickfont: { size: 9 },
                angle: 45,
            },
            bgcolor: 'transparent',
        },
    };

    Plotly.newPlot(el, traces, layout, PLOTLY_CONFIG);
}


function createScatterChart(elementId, data, bestLine, bestFill, opts) {
    opts = opts || {};
    if (!data) return;
    const el = document.getElementById(elementId);
    if (!el) return;

    // Group points into 2 traces: Sessions (circle), Spot Checks (square)
    // Favorites are sessions colored with the favorite color (no special symbol)
    const sessions = { x: [], y: [], colors: [], ids: [] };
    const checks = { x: [], y: [], colors: [], ids: [] };

    for (let i = 0; i < data.x.length; i++) {
        const color = _ratingColor(data.rating[i], data.favorite[i]);

        if (data.source_type[i] === 'spot_check') {
            checks.x.push(data.x[i]);
            checks.y.push(data.y[i]);
            checks.colors.push(color);
            checks.ids.push(data.id[i]);
        } else {
            sessions.x.push(data.x[i]);
            sessions.y.push(data.y[i]);
            sessions.colors.push(color);
            sessions.ids.push(data.id[i]);
        }
    }

    const traces = [];

    if (sessions.x.length > 0) {
        traces.push({
            x: sessions.x,
            y: sessions.y,
            customdata: sessions.ids,
            mode: 'markers',
            type: 'scatter',
            name: 'Sessions',
            marker: {
                color: sessions.colors,
                size: 9,
                line: { color: '#374151', width: 1 },
                symbol: 'circle',
            },
        });
    }

    if (checks.x.length > 0) {
        traces.push({
            x: checks.x,
            y: checks.y,
            customdata: checks.ids,
            mode: 'markers',
            type: 'scatter',
            name: 'Spot Checks',
            marker: {
                color: checks.colors,
                size: 10,
                line: { color: '#374151', width: 1 },
                symbol: 'square',
            },
        });
    }

    const shapes = [];
    if (data.best_rect) {
        const br = data.best_rect;
        if (opts.circularX && br.x_min > br.x_max) {
            // Wrapping range (e.g. 350°–10°): draw two rects
            shapes.push({
                type: 'rect', x0: br.x_min, x1: 360,
                y0: br.y_min, y1: br.y_max,
                line: { color: bestLine, width: 2, dash: 'dash' },
                fillcolor: bestFill,
            });
            shapes.push({
                type: 'rect', x0: 0, x1: br.x_max,
                y0: br.y_min, y1: br.y_max,
                line: { color: bestLine, width: 2, dash: 'dash' },
                fillcolor: bestFill,
            });
        } else {
            shapes.push({
                type: 'rect', x0: br.x_min, x1: br.x_max,
                y0: br.y_min, y1: br.y_max,
                line: { color: bestLine, width: 2, dash: 'dash' },
                fillcolor: bestFill,
            });
        }
        // Invisible trace for "Best range" legend entry
        traces.push({
            x: [null], y: [null],
            type: 'scatter', mode: 'lines',
            name: 'Best range',
            line: { color: bestLine, width: 2, dash: 'dash' },
        });
    }

    const xaxis = {
        title: { text: data.x_label, font: { size: 11 } },
        tickfont: { size: 10 },
        gridcolor: 'rgba(0,0,0,0.06)',
    };
    if (opts.circularX) {
        xaxis.range = [0, 360];
        xaxis.tickmode = 'array';
        xaxis.tickvals = [0, 45, 90, 135, 180, 225, 270, 315, 360];
        xaxis.ticktext = ['N', '45\u00B0', 'E', '135\u00B0', 'S', '225\u00B0', 'W', '315\u00B0', 'N'];
    }

    const layout = {
        ...BASE_LAYOUT,
        showlegend: true,
        legend: LEGEND_DEFAULTS,
        xaxis: xaxis,
        yaxis: {
            title: { text: data.y_label, font: { size: 11 } },
            tickfont: { size: 10 },
            gridcolor: 'rgba(0,0,0,0.06)',
        },
        shapes: shapes,
    };

    Plotly.newPlot(el, traces, layout, PLOTLY_CONFIG);

    // Click handler: navigate to session/spot check detail
    const sessionUrl = el.getAttribute('data-session-url');
    const checkUrl = el.getAttribute('data-check-url');
    if (sessionUrl || checkUrl) {
        el.on('plotly_click', function(eventData) {
            const pt = eventData.points[0];
            if (!pt || pt.customdata == null) return;
            const traceName = pt.data.name;
            const urlTemplate = traceName === 'Spot Checks' ? checkUrl : sessionUrl;
            if (!urlTemplate) return;
            window.location.href = urlTemplate.replace('/0/', '/' + pt.customdata + '/');
        });
        el.style.cursor = 'pointer';
    }
}


// --- Helpers ---

function _buildArcTrace(minDeg, maxDeg, rMax, fillcolor, linecolor) {
    const theta = [0];
    const r = [0];

    let start = minDeg;
    let end = maxDeg;
    if (start > end) {
        end += 360;
    }
    const step = 2;
    for (let a = start; a <= end; a += step) {
        theta.push(a % 360);
        r.push(rMax);
    }
    theta.push(end % 360);
    r.push(rMax);
    theta.push(0);
    r.push(0);

    return {
        type: 'scatterpolar',
        r: r,
        theta: theta,
        mode: 'lines',
        fill: 'toself',
        fillcolor: fillcolor,
        line: { color: linecolor, width: 1, dash: 'dash' },
        name: 'Best range',
        showlegend: true,
        hoverinfo: 'none',
    };
}


const GARMIN_METRICS = [
    { key: 'total_waves', label: 'Total Waves' },
    { key: 'surf_distance', label: 'Surf Distance (m)' },
    { key: 'max_speed', label: 'Max Speed (m/s)' },
    { key: 'longest_wave', label: 'Longest Wave (m)' },
    { key: 'session_time', label: 'Session Time (min)' },
];


function createBubbleChart(elementId, data, metricKey, metricLabel, bestLine, bestFill, opts) {
    opts = opts || {};
    if (!data) return;
    const el = document.getElementById(elementId);
    if (!el) return;

    const sizes = data[metricKey] || [];
    const hasValues = sizes.some(v => v != null && v > 0);
    if (!hasValues) {
        el.innerHTML = '<p class="text-sm text-gray-400 text-center py-8">No data for this metric</p>';
        return;
    }

    // Compute bubble sizes: normalize to area, with min size for null/0
    const maxVal = Math.max(...sizes.filter(v => v != null && v > 0));
    const MIN_SIZE = 6;
    const MAX_SIZE = 30;
    const displaySizes = sizes.map(v =>
        (v != null && v > 0) ? MIN_SIZE + (MAX_SIZE - MIN_SIZE) * Math.sqrt(v / maxVal) : MIN_SIZE
    );

    const colors = [];
    for (let i = 0; i < data.x.length; i++) {
        colors.push(_ratingColor(data.rating[i], data.favorite[i]));
    }

    // Build hover text
    const hoverText = [];
    for (let i = 0; i < data.x.length; i++) {
        const val = sizes[i] != null ? (metricKey === 'session_time' ? Math.round(sizes[i]) : sizes[i]) : '—';
        hoverText.push(`${data.x_label}: ${data.x[i]}<br>${data.y_label}: ${data.y[i]}<br>${metricLabel}: ${val}`);
    }

    const traces = [{
        x: data.x,
        y: data.y,
        customdata: data.id,
        mode: 'markers',
        type: 'scatter',
        name: 'Sessions',
        text: hoverText,
        hoverinfo: 'text',
        marker: {
            color: colors,
            size: displaySizes,
            line: { color: '#374151', width: 1 },
            symbol: 'circle',
        },
    }];

    // Best range shapes (reuse scatter pattern)
    const shapes = [];
    if (data.best_rect) {
        const br = data.best_rect;
        if (opts.circularX && br.x_min > br.x_max) {
            shapes.push({
                type: 'rect', x0: br.x_min, x1: 360,
                y0: br.y_min, y1: br.y_max,
                line: { color: bestLine, width: 2, dash: 'dash' },
                fillcolor: bestFill,
            });
            shapes.push({
                type: 'rect', x0: 0, x1: br.x_max,
                y0: br.y_min, y1: br.y_max,
                line: { color: bestLine, width: 2, dash: 'dash' },
                fillcolor: bestFill,
            });
        } else {
            shapes.push({
                type: 'rect', x0: br.x_min, x1: br.x_max,
                y0: br.y_min, y1: br.y_max,
                line: { color: bestLine, width: 2, dash: 'dash' },
                fillcolor: bestFill,
            });
        }
        traces.push({
            x: [null], y: [null],
            type: 'scatter', mode: 'lines',
            name: 'Best range',
            line: { color: bestLine, width: 2, dash: 'dash' },
        });
    }

    const xaxis = {
        title: { text: data.x_label, font: { size: 11 } },
        tickfont: { size: 10 },
        gridcolor: 'rgba(0,0,0,0.06)',
    };
    if (opts.circularX) {
        xaxis.range = [0, 360];
        xaxis.tickmode = 'array';
        xaxis.tickvals = [0, 45, 90, 135, 180, 225, 270, 315, 360];
        xaxis.ticktext = ['N', '45\u00B0', 'E', '135\u00B0', 'S', '225\u00B0', 'W', '315\u00B0', 'N'];
    }

    const layout = {
        ...BASE_LAYOUT,
        showlegend: true,
        legend: LEGEND_DEFAULTS,
        xaxis: xaxis,
        yaxis: {
            title: { text: data.y_label, font: { size: 11 } },
            tickfont: { size: 10 },
            gridcolor: 'rgba(0,0,0,0.06)',
        },
        shapes: shapes,
    };

    Plotly.newPlot(el, traces, layout, PLOTLY_CONFIG);

    // Click handler: navigate to session detail
    const sessionUrl = el.getAttribute('data-session-url');
    if (sessionUrl) {
        el.on('plotly_click', function(eventData) {
            const pt = eventData.points[0];
            if (!pt || pt.customdata == null) return;
            window.location.href = sessionUrl.replace('/0/', '/' + pt.customdata + '/');
        });
        el.style.cursor = 'pointer';
    }
}


function initGarminBubbleCharts(data) {
    if (!data || !data.has_garmin_data) return;

    const select = document.getElementById('garmin-metric-select');
    if (!select) return;

    function render() {
        const metricKey = select.value;
        const metric = GARMIN_METRICS.find(m => m.key === metricKey);
        const metricLabel = metric ? metric.label : metricKey;

        createBubbleChart('chart-garmin-swell-bubble', data.garmin_swell_bubble,
            metricKey, metricLabel, WC.bestSwellLine, WC.bestSwellFill);
        createBubbleChart('chart-garmin-wind-bubble', data.garmin_wind_bubble,
            metricKey, metricLabel, WC.bestWindLine, WC.bestWindFill, { circularX: true });
    }

    select.addEventListener('change', render);
    render();
}


function initSessionCharts() {
    const dataEl = document.getElementById('chart-data');
    if (!dataEl) return;

    const data = JSON.parse(dataEl.textContent);

    createHistogram('chart-swell-height', data.swell_height,
        WC.bestSwellLine, WC.bestSwellFill);
    createPolarChart('chart-swell-direction', data.swell_direction,
        WC.bestSwellLine, WC.bestSwellFill);
    createScatterChart('chart-swell-scatter', data.swell_scatter,
        WC.bestSwellLine, WC.bestSwellFill);
    createHistogram('chart-wind-gust', data.wind_gust,
        WC.bestWindLine, WC.bestWindFill);
    createPolarChart('chart-wind-direction', data.wind_direction,
        WC.bestWindLine, WC.bestWindFill);
    createScatterChart('chart-wind-scatter', data.wind_scatter,
        WC.bestWindLine, WC.bestWindFill, { circularX: true });
    createHistogram('chart-tide-phase', data.tide_phase,
        WC.bestTideLine, WC.bestTideFill);
    createScatterChart('chart-tide-scatter', data.tide_scatter,
        WC.bestTideLine, WC.bestTideFill);

    initGarminBubbleCharts(data);
}
