/**
 * Session condition distribution charts for spot detail Insights tab.
 * Uses Plotly.js for histograms, polar bar charts (wind rose), and scatter plots.
 *
 * Expects a JSON script tag with id="chart-data" containing chart data from server.
 * Lazy-initializes when Insights tab becomes visible.
 */

// Weather colors from centralized tokens (WC global from weather-colors.js)
const COLORS = {
    swellAll: WC.rgba(WC.swell, 0.6),
    swellBorder: WC.swell,
    windAll: WC.rgba(WC.wind, 0.6),
    windBorder: WC.wind,
    fav: 'rgba(245, 158, 11, 0.85)',
    favBorder: 'rgba(245, 158, 11, 1)',
    bestSwellLine: WC.bestSwellLine,
    bestSwellFill: WC.bestSwellFill,
    bestWindLine: WC.bestWindLine,
    bestWindFill: WC.bestWindFill,
};

const PLOTLY_CONFIG = {
    displayModeBar: false,
    responsive: true,
};

const BASE_LAYOUT = {
    paper_bgcolor: 'transparent',
    plot_bgcolor: 'transparent',
    margin: { t: 10, r: 20, b: 40, l: 45 },
    font: { family: 'Inter, system-ui, sans-serif', size: 12, color: '#374151' },
    legend: {
        orientation: 'h',
        yanchor: 'bottom',
        y: 1.02,
        xanchor: 'center',
        x: 0.5,
        font: { size: 11 },
    },
};


function createHistogram(elementId, data, fillColor, borderColor, bestLine, bestFill) {
    if (!data) return;
    const el = document.getElementById(elementId);
    if (!el) return;

    const traces = [
        {
            x: data.bin_centers,
            y: data.all_counts,
            type: 'bar',
            name: 'All',
            marker: { color: fillColor, line: { color: borderColor, width: 1 } },
            hoverinfo: 'none',
        },
        {
            x: data.bin_centers,
            y: data.fav_counts,
            type: 'bar',
            name: 'Favorites',
            marker: {
                color: 'rgba(245, 158, 11, 0.15)',
                line: { color: COLORS.favBorder, width: 2 },
            },
            hoverinfo: 'none',
        },
    ];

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
    }

    const layout = {
        ...BASE_LAYOUT,
        barmode: 'overlay',
        xaxis: {
            title: { text: data.unit, font: { size: 11 } },
            tickangle: -45,
            tickfont: { size: 10 },
        },
        yaxis: {
            title: { text: 'Sessions', font: { size: 11 } },
            tickfont: { size: 10 },
        },
        shapes: shapes,
    };

    Plotly.newPlot(el, traces, layout, PLOTLY_CONFIG);
}


function createPolarChart(elementId, data, fillColor, borderColor, bestLine, bestFill) {
    if (!data) return;
    const el = document.getElementById(elementId);
    if (!el) return;

    const numSectors = data.angles.length;
    const sectorWidth = 360 / numSectors;
    const halfWidth = sectorWidth / 2;

    const traces = [
        {
            type: 'barpolar',
            r: data.all_counts,
            theta: data.angles,
            name: 'All',
            marker: {
                color: fillColor,
                line: { color: borderColor, width: 1 },
            },
            width: Array(numSectors).fill(sectorWidth),
            hoverinfo: 'none',
        },
    ];

    // Favorites as step outline (scatterpolar)
    const hasFavs = data.fav_counts.some(c => c > 0);
    if (hasFavs) {
        const stepTrace = _buildPolarStepOutline(data.angles, data.fav_counts, sectorWidth);
        traces.push(stepTrace);
    }

    // Build best_* range highlight as a filled scatterpolar trace
    if (data.best_min != null && data.best_max != null) {
        const arcTrace = _buildArcTrace(data.best_min, data.best_max,
            Math.max(...data.all_counts) * 1.15, bestFill, bestLine);
        traces.push(arcTrace);
    }

    const layout = {
        ...BASE_LAYOUT,
        margin: { t: 60, r: 40, b: 40, l: 40 },
        legend: {
            orientation: 'h',
            yanchor: 'bottom',
            y: 1.08,
            xanchor: 'center',
            x: 0.5,
            font: { size: 11 },
        },
        polar: {
            angularaxis: {
                direction: 'clockwise',
                rotation: 90,  // N at top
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
        showlegend: true,
    };

    Plotly.newPlot(el, traces, layout, PLOTLY_CONFIG);
}


function createScatterChart(elementId, data, bestLine, bestFill) {
    if (!data) return;
    const el = document.getElementById(elementId);
    if (!el) return;

    const traces = [
        {
            x: data.all_x,
            y: data.all_y,
            mode: 'markers',
            type: 'scatter',
            name: 'All',
            marker: {
                color: COLORS.swellAll,
                size: 8,
                line: { color: COLORS.swellBorder, width: 1 },
            },
        },
    ];

    if (data.fav_x.length > 0) {
        traces.push({
            x: data.fav_x,
            y: data.fav_y,
            mode: 'markers',
            type: 'scatter',
            name: 'Favorites',
            marker: {
                color: COLORS.fav,
                size: 12,
                line: { color: '#000', width: 1 },
                symbol: 'diamond',
            },
        });
    }

    const shapes = [];
    if (data.best_rect) {
        shapes.push({
            type: 'rect',
            x0: data.best_rect.x_min,
            x1: data.best_rect.x_max,
            y0: data.best_rect.y_min,
            y1: data.best_rect.y_max,
            line: { color: bestLine, width: 2, dash: 'dash' },
            fillcolor: bestFill,
        });
    }

    const layout = {
        ...BASE_LAYOUT,
        xaxis: {
            title: { text: data.x_label, font: { size: 11 } },
            tickfont: { size: 10 },
            gridcolor: 'rgba(0,0,0,0.06)',
        },
        yaxis: {
            title: { text: data.y_label, font: { size: 11 } },
            tickfont: { size: 10 },
            gridcolor: 'rgba(0,0,0,0.06)',
        },
        shapes: shapes,
    };

    Plotly.newPlot(el, traces, layout, PLOTLY_CONFIG);
}


// --- Helpers ---

function _buildPolarStepOutline(angles, counts, sectorWidth) {
    // Build a scatterpolar "step" outline for favorites overlay.
    // For each sector, draw the outer edge at the fav count radius,
    // creating a stepped outline around each sector.
    const halfWidth = sectorWidth / 2;
    const theta = [];
    const r = [];

    for (let i = 0; i < angles.length; i++) {
        const leftEdge = (angles[i] - halfWidth + 360) % 360;
        const rightEdge = (angles[i] + halfWidth) % 360;
        // Left edge of sector at this count
        theta.push(leftEdge);
        r.push(counts[i]);
        // Right edge of sector at this count
        theta.push(rightEdge);
        r.push(counts[i]);
    }
    // Close the loop back to the first point
    theta.push(theta[0]);
    r.push(r[0]);

    return {
        type: 'scatterpolar',
        r: r,
        theta: theta,
        mode: 'lines',
        line: { color: COLORS.favBorder, width: 2.5 },
        name: 'Favorites',
        showlegend: true,
        hoverinfo: 'none',
    };
}


function _buildArcTrace(minDeg, maxDeg, rMax, fillcolor, linecolor) {
    // Build a filled scatterpolar trace representing the best_* direction arc.
    const theta = [0];  // start at center
    const r = [0];

    // Generate arc points
    let start = minDeg;
    let end = maxDeg;
    // Handle wraparound (e.g. 350 to 10)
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
    // Close back to center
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


function initSessionCharts() {
    const dataEl = document.getElementById('chart-data');
    if (!dataEl) return;

    const data = JSON.parse(dataEl.textContent);

    createHistogram('chart-swell-height', data.swell_height,
        COLORS.swellAll, COLORS.swellBorder, COLORS.bestSwellLine, COLORS.bestSwellFill);
    createPolarChart('chart-swell-direction', data.swell_direction,
        COLORS.swellAll, COLORS.swellBorder, COLORS.bestSwellLine, COLORS.bestSwellFill);
    createScatterChart('chart-swell-scatter', data.swell_scatter,
        COLORS.bestSwellLine, COLORS.bestSwellFill);
    createHistogram('chart-wind-speed', data.wind_speed,
        COLORS.windAll, COLORS.windBorder, COLORS.bestWindLine, COLORS.bestWindFill);
    createHistogram('chart-wind-gust', data.wind_gust,
        COLORS.windAll, COLORS.windBorder, COLORS.bestWindLine, COLORS.bestWindFill);
    createPolarChart('chart-wind-direction', data.wind_direction,
        COLORS.windAll, COLORS.windBorder, COLORS.bestWindLine, COLORS.bestWindFill);
}
