/**
 * Conditions visualization component (forecast + historical weather).
 * Time slider with tide curve, SVG compass, bar charts, and sparkline charts.
 * All driven by Alpine.js reactivity.
 *
 * Colors from chart-colors.js (WC) — CSS tokens defined in styles.css @theme:
 *   Swell:     blue-500  — primary swell data
 *   2nd Swell: blue-300  — secondary swell
 *   Wind:      teal-500  — wind / gusts
 *   Best ranges are variable-colored (blue for swell, teal for wind)
 */

// Color constants from centralized tokens (WC global from chart-colors.js)
const FC = {
    swell:       WC.swell,
    swellFill:   WC.swellFill,
    swellBorder: WC.swellBorder,
    swell2nd:    WC.swell2nd,
    wind:        WC.wind,
    windFill:    WC.windFill,
    windBorder:  WC.windBorder,
    gray:        '#9ca3af',
};

function dayHourToX(hour, width, padding) {
    const clamped = Math.max(0, Math.min(24, Number(hour)));
    return padding + (clamped / 24) * (width - 2 * padding);
}

function finiteDayHour(value) {
    if (value == null || (typeof value === 'string' && value.trim() === '')) return null;
    const hour = Number(value);
    return Number.isFinite(hour) ? hour : null;
}

/* eslint-disable no-unused-vars */
function conditionsViz(rawData) {
    return {
        data: rawData,
        sliderHour: Math.min(23, Math.max(0, Math.round(rawData.now_hour || 12))),
        dragging: false,
        _hourMap: null,

        // --- Computed ---

        _getHourMap() {
            if (!this._hourMap) {
                this._hourMap = {};
                for (const h of this.data.hours) {
                    this._hourMap[h.hour] = h;
                }
            }
            return this._hourMap;
        },

        get currentHour() {
            const hr = Math.max(0, Math.min(23, this.sliderHour));
            return this._getHourMap()[hr] || this.data.hours[0] || {};
        },

        get currentTimeLabel() {
            return this.currentHour.time_label || '--:--';
        },

        get currentTemp() {
            const t = this.currentHour.air_temperature;
            const u = (this.data.units || {}).air_temperature || '°C';
            return t != null ? Math.round(t) + u : '';
        },

        get currentSeaLevel() {
            // Interpolate from fine-grained tide data at slider position
            const tide = this.data.tide;
            const u = (this.data.units || {}).sea_level || 'm';
            if (tide && tide.length) {
                const hr = this.sliderHour;
                // Find bracketing points
                let lo = null, hi = null;
                for (let i = 0; i < tide.length; i++) {
                    if (tide[i].hour <= hr) lo = tide[i];
                    if (tide[i].hour >= hr && hi === null) hi = tide[i];
                }
                if (lo && hi && lo !== hi) {
                    const t = (hr - lo.hour) / (hi.hour - lo.hour);
                    return (lo.height + t * (hi.height - lo.height)).toFixed(2) + u;
                }
                if (lo) return lo.height.toFixed(2) + u;
                if (hi) return hi.height.toFixed(2) + u;
            }
            // Fallback to hourly sea_level
            const s = this.currentHour.sea_level;
            return s != null ? s.toFixed(2) + u : '';
        },

        get tideExtremes() {
            // Use pre-computed extremes from server (pyTMD 10-min resolution)
            const extremes = this.data.tide_extremes;
            const u = (this.data.units || {}).sea_level || 'm';
            if (extremes && extremes.length) {
                return extremes.map(e => ({
                    type: e.type,
                    label: `${e.height.toFixed(2)}${u} @ ${e.time_label}`,
                }));
            }
            // Fallback: detect from hourly sea_level
            const hrs = this.data.hours.filter(h => h.sea_level != null);
            if (hrs.length < 3) return [];
            const levels = hrs.map(h => h.sea_level);
            const result = [];
            for (let i = 1; i < levels.length - 1; i++) {
                if (levels[i] > levels[i - 1] && levels[i] > levels[i + 1]) {
                    result.push({ type: 'high', label: `${levels[i].toFixed(2)}${u} @ ${hrs[i].time_label}` });
                } else if (levels[i] < levels[i - 1] && levels[i] < levels[i + 1]) {
                    result.push({ type: 'low', label: `${levels[i].toFixed(2)}${u} @ ${hrs[i].time_label}` });
                }
            }
            return result;
        },


        // --- Init ---

        init() {
            this.$nextTick(() => {
                this.renderTimeSlider();
                this.renderCompass();
                this.renderSparklines();
            });
            this.$watch('sliderHour', () => {
                this.updateSliderPosition();
                this.renderCompass();
                this.updateSparklineCursor();
            });
        },

        // ===================
        // TIME SLIDER
        // ===================

        _tidePoints: null,  // Array of {x, y, hour} for all tide points

        renderTimeSlider() {
            const svg = this.$refs.timeSlider;
            if (!svg) return;

            const W = 600, H = 80;
            const PAD_TOP = 10, PAD_BOT = 12;
            const PLOT_H = H - PAD_TOP - PAD_BOT;
            const srH = this.data.sunrise_hour;
            const ssH = this.data.sunset_hour;

            // Use the full local civil day; hour 24 is the right boundary.
            const PAD_X = 25;
            const hourToX = (hour) => dayHourToX(hour, W, PAD_X);

            // Build tide curve points from fine-grained data or hourly fallback
            const tide = this.data.tide;
            let levels, hours;
            if (tide && tide.length) {
                levels = tide.map(t => t.height);
                hours = tide.map(t => t.hour);
            } else {
                const hourMap = this._getHourMap();
                levels = [];
                hours = [];
                for (let i = 0; i < 24; i++) {
                    const h = hourMap[i];
                    levels.push(h && h.sea_level != null ? h.sea_level : 0);
                    hours.push(i);
                }
            }
            const minLvl = Math.min(...levels);
            const maxLvl = Math.max(...levels);
            const range = maxLvl - minLvl || 1;

            // Build tide points array (used for curve + slider positioning)
            this._tidePoints = [];
            const sortedPoints = [];
            for (let i = 0; i < levels.length; i++) {
                const pt = {
                    x: hourToX(hours[i]),
                    y: PAD_TOP + PLOT_H * (1 - (levels[i] - minLvl) / range),
                    hour: hours[i],
                };
                this._tidePoints.push(pt);
                sortedPoints.push(pt);
            }

            const srX = hourToX(srH);
            const ssX = hourToX(ssH);

            let html = '<defs>';
            html += `<linearGradient id="daylightGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stop-color="#fbbf24" stop-opacity="0.2"/>
                <stop offset="100%" stop-color="#fbbf24" stop-opacity="0.03"/>
            </linearGradient>`;
            html += '</defs>';

            // Night regions
            html += `<rect x="0" y="0" width="${srX}" height="${H - PAD_BOT}" fill="#1e293b" opacity="0.06" rx="3"/>`;
            html += `<rect x="${ssX}" y="0" width="${W - ssX}" height="${H - PAD_BOT}" fill="#1e293b" opacity="0.06" rx="3"/>`;

            // Daylight fill
            html += `<rect x="${srX}" y="0" width="${ssX - srX}" height="${H - PAD_BOT}" fill="url(#daylightGrad)"/>`;

            // Tide curve (sorted by hour 0-23)
            const pathD = this._smoothPath(sortedPoints);

            // Fill under curve in daylight zone
            html += `<clipPath id="daylightClip"><rect x="${srX}" y="0" width="${ssX - srX}" height="${H}"/></clipPath>`;
            const lastPt = sortedPoints[sortedPoints.length - 1];
            const firstPt = sortedPoints[0];
            html += `<path d="${pathD} L ${lastPt.x},${H - PAD_BOT} L ${firstPt.x},${H - PAD_BOT} Z" fill="#fbbf24" opacity="0.1" clip-path="url(#daylightClip)"/>`;

            // Tide curve line
            html += `<path d="${pathD}" fill="none" stroke="${FC.gray}" stroke-width="1.5" opacity="0.4"/>`;

            // X-axis: hour ticks
            for (let i = 0; i < 24; i += 3) {
                const x = hourToX(i);
                html += `<line data-time-tick="${i}" x1="${x}" y1="${H - PAD_BOT}" x2="${x}" y2="${H - PAD_BOT + 4}" stroke="#d1d5db" stroke-width="0.5"/>`;
                html += `<text x="${x}" y="${H - 8}" text-anchor="middle" fill="#9ca3af" font-size="8">${String(i).padStart(2, '0')}</text>`;
            }

            // Highlight bands (session duration, spot check marker, etc.)
            for (const hl of (this.data.highlights || [])) {
                const startHour = finiteDayHour(hl.startHour);
                if (startHour == null) continue;
                const x1 = hourToX(startHour);
                if (hl.endHour != null) {
                    const endHour = finiteDayHour(hl.endHour);
                    if (endHour == null || endHour < startHour) continue;
                    const x2 = hourToX(endHour);
                    html += `<rect data-highlight="interval" x="${x1}" y="0" width="${x2 - x1}" height="${H - PAD_BOT}" fill="${hl.color}" opacity="0.10" rx="2"/>`;
                    html += `<line data-highlight="start" x1="${x1}" y1="0" x2="${x1}" y2="${H - PAD_BOT}" stroke="${hl.color}" stroke-width="1" stroke-dasharray="3 2" opacity="0.6"/>`;
                    html += `<line data-highlight="end" x1="${x2}" y1="0" x2="${x2}" y2="${H - PAD_BOT}" stroke="${hl.color}" stroke-width="1" stroke-dasharray="3 2" opacity="0.6"/>`;
                } else {
                    html += `<line data-highlight="point" x1="${x1}" y1="0" x2="${x1}" y2="${H - PAD_BOT}" stroke="${hl.color}" stroke-width="1.5" stroke-dasharray="4 2" opacity="0.7"/>`;
                }
            }

            // Sun indicator
            html += `<circle id="sunDot" cx="0" cy="0" r="10" fill="#fbbf24" stroke="#f59e0b" stroke-width="2" style="cursor:grab; filter: drop-shadow(0 1px 2px rgba(0,0,0,0.15));"/>`;

            svg.innerHTML = html;
            this.updateSliderPosition();
        },

        updateSliderPosition() {
            const sun = this.$refs.timeSlider?.querySelector('#sunDot');
            if (!sun || !this._tidePoints || !this._tidePoints.length) return;

            const hr = Math.max(0, Math.min(23, this.sliderHour));
            // Interpolate position from fine-grained tide points
            const pts = this._tidePoints;
            let lo = pts[0], hi = pts[pts.length - 1];
            for (let i = 0; i < pts.length - 1; i++) {
                if (pts[i].hour <= hr && pts[i + 1].hour >= hr) {
                    lo = pts[i];
                    hi = pts[i + 1];
                    break;
                }
            }
            if (lo.hour === hi.hour) {
                sun.setAttribute('cx', lo.x);
                sun.setAttribute('cy', lo.y);
            } else {
                const t = (hr - lo.hour) / (hi.hour - lo.hour);
                sun.setAttribute('cx', lo.x + t * (hi.x - lo.x));
                sun.setAttribute('cy', lo.y + t * (hi.y - lo.y));
            }
        },

        startDrag(e) {
            this.dragging = true;
            e.target.setPointerCapture?.(e.pointerId);
            this._dragUpdate(e);
        },

        onDrag(e) {
            if (!this.dragging) return;
            this._dragUpdate(e);
        },

        endDrag() {
            this.dragging = false;
        },

        // Convert pointer x position to hour (0-23) within an SVG element
        // padFrac: horizontal padding as fraction of element width (0-1)
        _pointerToHour(e, el, padFrac) {
            const rect = el.getBoundingClientRect();
            const frac = (e.clientX - rect.left) / rect.width;
            return Math.max(0, Math.min(23, Math.round((frac - padFrac) / (1 - 2 * padFrac) * 24)));
        },

        _dragUpdate(e) {
            const svg = this.$refs.timeSlider;
            if (!svg) return;
            this.sliderHour = this._pointerToHour(e, svg, 25 / 600);
        },

        // Sparkline cursor drag — syncs with time slider
        sparkDragStart(e) {
            this._sparkDragging = true;
            e.target.setPointerCapture?.(e.pointerId);
            this._sparkDragUpdate(e);
        },
        sparkDrag(e) {
            if (!this._sparkDragging) return;
            this._sparkDragUpdate(e);
        },
        sparkDragEnd() {
            this._sparkDragging = false;
        },
        _sparkDragUpdate(e) {
            const svg = this.$refs.sparklines;
            if (!svg) return;
            const pad = (this._sparkMeta?.PAD || 4) / (svg.clientWidth || 600);
            this.sliderHour = this._pointerToHour(e, svg, pad);
        },

        snapToNow() {
            this.sliderHour = Math.round(this.data.now_hour || 12);
        },

        _smoothPath(points) {
            if (points.length < 2) return '';
            let d = `M ${points[0].x},${points[0].y}`;
            for (let i = 0; i < points.length - 1; i++) {
                const p0 = points[Math.max(0, i - 1)];
                const p1 = points[i];
                const p2 = points[Math.min(points.length - 1, i + 1)];
                const p3 = points[Math.min(points.length - 1, i + 2)];
                const cp1x = p1.x + (p2.x - p0.x) / 6;
                const cp1y = p1.y + (p2.y - p0.y) / 6;
                const cp2x = p2.x - (p3.x - p1.x) / 6;
                const cp2y = p2.y - (p3.y - p1.y) / 6;
                d += ` C ${cp1x},${cp1y} ${cp2x},${cp2y} ${p2.x},${p2.y}`;
            }
            return d;
        },

        // ===================
        // SVG COMPASS
        // ===================

        renderCompass() {
            const svg = this.$refs.compassSvg;
            if (!svg) return;

            const CX = 200, CY = 200, R = 140;
            const h = this.currentHour;
            const p = this.data.prefs || {};

            let html = '';

            // Outer circle + grid rings
            html += `<circle cx="${CX}" cy="${CY}" r="${R}" fill="none" stroke="#e5e7eb" stroke-width="1"/>`;
            html += `<circle cx="${CX}" cy="${CY}" r="${R * 0.66}" fill="none" stroke="#f3f4f6" stroke-width="0.5"/>`;
            html += `<circle cx="${CX}" cy="${CY}" r="${R * 0.33}" fill="none" stroke="#f3f4f6" stroke-width="0.5"/>`;

            // Tick marks every 30 degrees
            for (let deg = 0; deg < 360; deg += 30) {
                const rad = (deg - 90) * Math.PI / 180;
                const x1 = CX + Math.cos(rad) * (R - 4);
                const y1 = CY + Math.sin(rad) * (R - 4);
                const x2 = CX + Math.cos(rad) * (R + 2);
                const y2 = CY + Math.sin(rad) * (R + 2);
                html += `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="#d1d5db" stroke-width="1"/>`;
            }

            // Cardinal labels
            const labels = [{d: 0, l: 'N'}, {d: 90, l: 'E'}, {d: 180, l: 'S'}, {d: 270, l: 'W'}];
            for (const {d, l} of labels) {
                const rad = (d - 90) * Math.PI / 180;
                const x = CX + Math.cos(rad) * (R + 16);
                const y = CY + Math.sin(rad) * (R + 16);
                html += `<text x="${x}" y="${y}" text-anchor="middle" dominant-baseline="central" fill="#6b7280" font-size="13" font-weight="600">${l}</text>`;
            }

            // Best range wedges
            if (p.swell_dir_min != null && p.swell_dir_max != null) {
                html += this._svgWedge(CX, CY, R * 0.9, p.swell_dir_min, p.swell_dir_max,
                    FC.swellFill, FC.swellBorder);
            }
            if (p.wind_dir_min != null && p.wind_dir_max != null) {
                html += this._svgWedge(CX, CY, R * 0.9, p.wind_dir_min, p.wind_dir_max,
                    FC.windFill, FC.windBorder);
            }

            // Formatting helpers
            const fmtV = (v, d) => v != null ? (Number.isInteger(v) ? v : v.toFixed(d || 1)) : '—';

            // Collect arrow info, then resolve label collisions
            const arrows = [];
            const units = this.data.units || {};
            const uHeight = units.swell_height || 'm';
            const uPeriod = units.swell_period || 's';
            const uWind = units.wind_speed || 'km/h';
            if (h.swell_direction != null) {
                html += this._svgArrow(CX, CY, R * 0.85, h.swell_direction, FC.swell, 2.5);
                arrows.push({
                    deg: h.swell_direction, color: FC.swell,
                    lines: [`${Math.round(h.swell_direction)}°`, `${fmtV(h.swell_height)}${uHeight} · ${fmtV(h.swell_period)}${uPeriod}`],
                });
            }
            if (h.secondary_swell_direction != null) {
                html += this._svgArrow(CX, CY, R * 0.6, h.secondary_swell_direction, FC.swell2nd, 1.5);
                arrows.push({
                    deg: h.secondary_swell_direction, color: FC.swell2nd,
                    lines: [`${Math.round(h.secondary_swell_direction)}°`, `${fmtV(h.secondary_swell_height)}${uHeight} · ${fmtV(h.secondary_swell_period)}${uPeriod}`],
                });
            }
            if (h.wind_direction != null) {
                html += this._svgArrow(CX, CY, R * 0.75, h.wind_direction, FC.wind, 2);
                const wLines = [`${Math.round(h.wind_direction)}°`, `${fmtV(h.wind_speed)} ${uWind}`];
                if (h.gust != null) wLines.push(`\u21E1 ${fmtV(h.gust)} ${uWind}`);
                arrows.push({ deg: h.wind_direction, color: FC.wind, lines: wLines });
            }

            // Position labels outside compass, then resolve overlaps by shifting vertically
            const labelH = 12; // line height
            const labelW = 80; // estimated max text width
            arrows.forEach(a => {
                a.labelR = R + 32;
                const rad = (a.deg - 90) * Math.PI / 180;
                a.lx = CX + Math.cos(rad) * a.labelR;
                a.ly = CY + Math.sin(rad) * a.labelR;
                a.totalH = a.lines.length * labelH;
            });
            // Iteratively push overlapping labels apart vertically
            for (let pass = 0; pass < 5; pass++) {
                for (let i = 0; i < arrows.length; i++) {
                    for (let j = i + 1; j < arrows.length; j++) {
                        const a = arrows[i], b = arrows[j];
                        // Check vertical overlap (with 4px gap)
                        const overlapY = !(a.ly + a.totalH + 4 < b.ly || b.ly + b.totalH + 4 < a.ly);
                        // Check horizontal proximity — labels on same side overlap
                        const overlapX = Math.abs(a.lx - b.lx) < labelW;
                        if (overlapY && overlapX) {
                            // Push apart: move upper label up, lower label down
                            const mid = (a.ly + b.ly) / 2;
                            const halfSpan = (a.totalH + b.totalH) / 2 + 6;
                            if (a.ly <= b.ly) {
                                a.ly = mid - halfSpan;
                                b.ly = mid + 6;
                            } else {
                                b.ly = mid - halfSpan;
                                a.ly = mid + 6;
                            }
                        }
                    }
                }
            }
            for (const a of arrows) {
                html += this._arrowLabel(CX, a.lx, a.ly, a.lines, a.color);
            }

            // Center dot
            html += `<circle cx="${CX}" cy="${CY}" r="3" fill="#6b7280"/>`;

            svg.innerHTML = html;
        },

        // Multi-line label at pre-computed position, clamped within viewBox
        _arrowLabel(cx, lx, ly, lines, color) {
            // Text anchor based on which side of compass center
            let anchor = 'middle';
            if (lx > cx + 20) anchor = 'start';
            else if (lx < cx - 20) anchor = 'end';

            // Clamp within viewBox (400x400) accounting for text anchor direction
            const totalH = lines.length * 12;
            const textW = 80;
            if (anchor === 'end') {
                lx = Math.max(textW + 5, Math.min(395, lx));
            } else if (anchor === 'start') {
                lx = Math.max(5, Math.min(395 - textW, lx));
            } else {
                lx = Math.max(textW / 2 + 5, Math.min(395 - textW / 2, lx));
            }
            ly = Math.max(10, Math.min(390 - totalH, ly));

            let html = '';
            lines.forEach((line, i) => {
                const fontSize = i === 0 ? 11 : 9;
                const weight = i === 0 ? 600 : 400;
                const opacity = i === 0 ? 1 : 0.8;
                html += `<text x="${lx}" y="${ly + i * 12}" text-anchor="${anchor}" dominant-baseline="central" fill="${color}" font-size="${fontSize}" font-weight="${weight}" opacity="${opacity}">${line}</text>`;
            });
            return html;
        },

        _svgWedge(cx, cy, r, startDeg, endDeg, fill, stroke) {
            let start = startDeg;
            let end = endDeg;
            if (start > end) end += 360;

            const points = [`${cx},${cy}`];
            for (let d = start; d <= end; d += 2) {
                const rad = ((d % 360) - 90) * Math.PI / 180;
                points.push(`${cx + Math.cos(rad) * r},${cy + Math.sin(rad) * r}`);
            }
            const radEnd = ((end % 360) - 90) * Math.PI / 180;
            points.push(`${cx + Math.cos(radEnd) * r},${cy + Math.sin(radEnd) * r}`);
            points.push(`${cx},${cy}`);

            return `<polygon points="${points.join(' ')}" fill="${fill}" stroke="${stroke}" stroke-width="1" stroke-dasharray="4 2"/>`;
        },

        _svgArrow(cx, cy, length, deg, color, width) {
            const rad = (deg - 90) * Math.PI / 180;
            const tipX = cx;
            const tipY = cy;
            const tailX = cx + Math.cos(rad) * length;
            const tailY = cy + Math.sin(rad) * length;

            const headLen = 8;
            const headAngle = 25 * Math.PI / 180;
            const dx = tipX - tailX;
            const dy = tipY - tailY;
            const angle = Math.atan2(dy, dx);
            const h1x = tipX - headLen * Math.cos(angle - headAngle);
            const h1y = tipY - headLen * Math.sin(angle - headAngle);
            const h2x = tipX - headLen * Math.cos(angle + headAngle);
            const h2y = tipY - headLen * Math.sin(angle + headAngle);

            let html = `<line x1="${tailX}" y1="${tailY}" x2="${tipX}" y2="${tipY}" stroke="${color}" stroke-width="${width}" stroke-linecap="round"/>`;
            html += `<polygon points="${tipX},${tipY} ${h1x},${h1y} ${h2x},${h2y}" fill="${color}"/>`;
            return html;
        },

        // Compass label from degrees (JS port of Python get_direction_display)
        _dirLabel(deg) {
            const dirs = [[0,'N'],[45,'NE'],[90,'E'],[135,'SE'],
                          [180,'S'],[225,'SW'],[270,'W'],[315,'NW']];
            const n = ((deg % 360) + 360) % 360;
            return dirs.reduce((a, b) => Math.abs(b[0] - n) < Math.abs(a[0] - n) ? b : a)[1];
        },

        // Small directional arrow for sparkline direction rows
        _svgMiniArrow(cx, cy, len, deg, color, opacity) {
            const rad = (deg - 90) * Math.PI / 180;
            // Arrow points toward center (where swell/wind comes FROM)
            const tailX = cx + Math.cos(rad) * len;
            const tailY = cy + Math.sin(rad) * len;
            const headLen = Math.max(3, len * 0.4);
            const dx = cx - tailX, dy = cy - tailY;
            const angle = Math.atan2(dy, dx);
            const h1x = cx - headLen * Math.cos(angle - 0.4);
            const h1y = cy - headLen * Math.sin(angle - 0.4);
            const h2x = cx - headLen * Math.cos(angle + 0.4);
            const h2y = cy - headLen * Math.sin(angle + 0.4);
            let html = `<line x1="${tailX}" y1="${tailY}" x2="${cx}" y2="${cy}" stroke="${color}" stroke-width="2" stroke-linecap="round" opacity="${opacity}"/>`;
            html += `<polygon points="${cx},${cy} ${h1x},${h1y} ${h2x},${h2y}" fill="${color}" opacity="${opacity}"/>`;
            return html;
        },

        // ===================
        // SPARKLINE CHARTS
        // ===================

        renderSparklines() {
            const container = this.$refs.sparklines;
            if (!container) return;

            const hrs = this.data.hours;
            const p = this.data.prefs || {};
            if (!hrs.length) return;

            // Conditions Rating sparkline — first row, color-coded by score bucket
            const hasScores = hrs.some(h => h.pref_score != null);
            const scoreColor = hasScores ? WC.ratingGood : WC.ratingUnrated;

            const u = this.data.units || {};
            const charts = [
                { field: 'pref_score', label: 'Conditions Rating', unit: '%', color: scoreColor, scoreRow: true },
                { field: 'swell_height', label: 'Swell Height', unit: u.swell_height || 'm', color: FC.swell, prefMin: p.swell_size_min, prefMax: p.swell_size_max, bestFill: WC.bestSwellFill, bestLine: WC.bestSwellLine },
                { field: 'swell_period', label: 'Swell Period', unit: u.swell_period || 's', color: FC.swell, prefMin: p.swell_period_min, prefMax: p.swell_period_max, bestFill: WC.bestSwellFill, bestLine: WC.bestSwellLine },
                { field: 'swell_direction', label: 'Swell Direction', type: 'direction', color: FC.swell, zeroField: 'swell_height' },
                { section: 'Secondary', color: FC.swell2nd },
                { field: 'secondary_swell_height', label: 'Swell Height', unit: u.swell_height || 'm', color: FC.swell2nd, prefMin: null, prefMax: null },
                { field: 'secondary_swell_period', label: 'Swell Period', unit: u.swell_period || 's', color: FC.swell2nd, prefMin: null, prefMax: null },
                { field: 'secondary_swell_direction', label: 'Swell Direction', type: 'direction', color: FC.swell2nd, zeroField: 'secondary_swell_height' },
                { field: 'wind_speed', label: 'Wind Speed', unit: u.wind_speed || 'km/h', color: FC.wind, prefMin: p.wind_speed_min, prefMax: p.wind_speed_max, bestFill: WC.bestWindFill, bestLine: WC.bestWindLine },
                { field: 'gust', label: 'Gusts', unit: u.gust || 'km/h', color: FC.wind, prefMin: null, prefMax: null },
                { field: 'wind_direction', label: 'Wind Direction', type: 'direction', color: FC.wind, zeroField: 'wind_speed' },
            ];

            const LABEL_H = 16, PLOT_H = 34, ROW_H = LABEL_H + PLOT_H, SECTION_H = 24;
            const PAD = 4;
            const W = container.clientWidth || 600;
            const hourToX = (hour) => dayHourToX(hour, W, PAD);
            const totalH = charts.reduce((sum, c) => sum + (c.section ? SECTION_H : ROW_H), 0);

            let html = '';
            let yOff = 0;

            charts.forEach((chart, ci) => {
                // Section header row
                if (chart.section) {
                    html += `<line x1="0" y1="${yOff}" x2="${W}" y2="${yOff}" stroke="#e5e7eb" stroke-width="0.5"/>`;
                    html += `<text x="${PAD}" y="${yOff + SECTION_H / 2}" dominant-baseline="central" fill="${chart.color}" font-size="10" font-weight="500">${chart.section}</text>`;
                    yOff += SECTION_H;
                    return;
                }

                // Separator line
                if (ci > 0) {
                    html += `<line x1="0" y1="${yOff}" x2="${W}" y2="${yOff}" stroke="#e5e7eb" stroke-width="0.5"/>`;
                }

                // Label row: name + day range on same line
                const plotTop = yOff + LABEL_H;
                const plotBot = yOff + ROW_H;
                html += `<text x="${PAD}" y="${yOff + LABEL_H / 2}" dominant-baseline="central" fill="${chart.color}" font-size="10" font-weight="500">${chart.label}</text>`;

                // Highlight bands (session duration, spot check marker, etc.)
                for (const hl of (this.data.highlights || [])) {
                    const startHour = finiteDayHour(hl.startHour);
                    if (startHour == null) continue;
                    const hx1 = hourToX(startHour);
                    if (hl.endHour != null) {
                        const endHour = finiteDayHour(hl.endHour);
                        if (endHour == null || endHour < startHour) continue;
                        const hx2 = hourToX(endHour);
                        html += `<rect data-highlight="interval" x="${hx1}" y="${plotTop}" width="${hx2 - hx1}" height="${PLOT_H}" fill="${hl.color}" opacity="0.10" rx="1"/>`;
                        html += `<line data-highlight="start" x1="${hx1}" y1="${plotTop}" x2="${hx1}" y2="${plotBot}" stroke="${hl.color}" stroke-width="1" stroke-dasharray="3 2" opacity="0.6"/>`;
                        html += `<line data-highlight="end" x1="${hx2}" y1="${plotTop}" x2="${hx2}" y2="${plotBot}" stroke="${hl.color}" stroke-width="1" stroke-dasharray="3 2" opacity="0.6"/>`;
                    } else {
                        html += `<line data-highlight="point" x1="${hx1}" y1="${plotTop}" x2="${hx1}" y2="${plotBot}" stroke="${hl.color}" stroke-width="1.5" stroke-dasharray="4 2" opacity="0.7"/>`;
                    }
                }

                if (chart.type === 'direction') {
                    // Range label next to name
                    const dirVals = hrs.filter(h => {
                        const mag = h[chart.zeroField];
                        return mag != null && mag !== 0 && h[chart.field] != null;
                    }).map(h => h[chart.field]);
                    if (dirVals.length) {
                        const minD = Math.round(Math.min(...dirVals));
                        const maxD = Math.round(Math.max(...dirVals));
                        html += `<text x="${W - PAD}" y="${yOff + LABEL_H / 2}" dominant-baseline="central" text-anchor="end" fill="${chart.color}" font-size="10" font-weight="500">${minD} - ${maxD}°</text>`;
                    }
                    // Direction arrows
                    const hourStep = (W - 2 * PAD) / 24;
                    const arrowLen = Math.min(13, hourStep * 0.55);
                    for (const h of hrs) {
                        const mag = h[chart.zeroField];
                        const dir = h[chart.field];
                        if (mag == null || mag === 0 || dir == null) continue;
                        const cx = hourToX(h.hour);
                        const cy = plotTop + PLOT_H / 2;
                        html += `<g data-direction-hour="${h.hour}">${this._svgMiniArrow(cx, cy, arrowLen, dir, chart.color, 0.55)}</g>`;
                    }
                } else {
                    // Standard sparkline row (or score row)
                    const rawVals = hrs.map(h => h[chart.field]).filter(v => v != null);
                    const vals = hrs.map(h => h[chart.field]).map(v => v != null ? v : 0);
                    // Score rows use fixed 0-1 scale; standard rows use dynamic max
                    const maxV = chart.scoreRow ? 1.0 : Math.max(...vals, 0.1) * 1.15;
                    const valToY = (v) => plotBot - 4 - ((v / maxV) * (PLOT_H - 8));

                    // Range label next to name
                    if (chart.scoreRow) {
                        if (rawVals.length) {
                            const lo = Math.round(Math.min(...rawVals) * 100);
                            const hi = Math.round(Math.max(...rawVals) * 100);
                            html += `<text x="${W - PAD}" y="${yOff + LABEL_H / 2}" dominant-baseline="central" text-anchor="end" fill="${chart.color}" font-size="10" font-weight="500">${lo} - ${hi}%</text>`;
                        } else {
                            html += `<text x="${W - PAD}" y="${yOff + LABEL_H / 2}" dominant-baseline="central" text-anchor="end" fill="${WC.ratingUnrated}" font-size="10" font-weight="500">–</text>`;
                        }
                    } else if (rawVals.length) {
                        const fmtR = (v) => Number.isInteger(v) ? v : v.toFixed(1);
                        const lo = fmtR(Math.min(...rawVals));
                        const hi = fmtR(Math.max(...rawVals));
                        html += `<text x="${W - PAD}" y="${yOff + LABEL_H / 2}" dominant-baseline="central" text-anchor="end" fill="${chart.color}" font-size="10" font-weight="500">${lo} - ${hi}${chart.unit}</text>`;
                    }

                    // Best range band (not for score rows)
                    if (!chart.scoreRow && chart.prefMin != null && chart.prefMax != null) {
                        const y1 = Math.max(plotTop, valToY(chart.prefMax));
                        const y2 = Math.min(plotBot, valToY(chart.prefMin));
                        if (y2 > y1) {
                            html += `<rect x="${PAD}" y="${y1}" width="${W - 2 * PAD}" height="${y2 - y1}" fill="${chart.bestFill}" rx="1"/>`;
                            html += `<line x1="${PAD}" y1="${y1}" x2="${W - PAD}" y2="${y1}" stroke="${chart.bestLine}" stroke-width="0.5" stroke-dasharray="3 2"/>`;
                            html += `<line x1="${PAD}" y1="${y2}" x2="${W - PAD}" y2="${y2}" stroke="${chart.bestLine}" stroke-width="0.5" stroke-dasharray="3 2"/>`;
                        }
                    }

                    // Area fill + line
                    if (rawVals.length) {
                        // Score rows: color segments by bucket
                        if (chart.scoreRow) {
                            for (let i = 0; i < hrs.length - 1; i++) {
                                const v0 = hrs[i][chart.field];
                                const v1 = hrs[i + 1][chart.field];
                                if (v0 == null && v1 == null) continue;
                                const avg = ((v0 || 0) + (v1 || 0)) / 2;
                                const segColor = avg >= 0.7 ? WC.ratingGood : avg >= 0.4 ? WC.ratingNeutral : WC.ratingPoor;
                                const x0 = hourToX(hrs[i].hour);
                                const x1 = hourToX(hrs[i + 1].hour);
                                const y0 = valToY(vals[i]);
                                const y1 = valToY(vals[i + 1]);
                                html += `<path d="M ${x0},${y0} L ${x1},${y1} L ${x1},${plotBot - 4} L ${x0},${plotBot - 4} Z" fill="${segColor}" opacity="0.15"/>`;
                                html += `<line x1="${x0}" y1="${y0}" x2="${x1}" y2="${y1}" stroke="${segColor}" stroke-width="1.5" opacity="0.7"/>`;
                            }
                        } else {
                            const points = hrs.map((h, i) => ({
                                x: hourToX(h.hour),
                                y: valToY(vals[i]),
                            }));
                            const linePath = this._smoothPath(points);
                            const lastPt = points[points.length - 1];
                            const firstPt = points[0];
                            html += `<path d="${linePath} L ${lastPt.x},${plotBot - 4} L ${firstPt.x},${plotBot - 4} Z" fill="${chart.color}" opacity="0.08"/>`;
                            html += `<path d="${linePath}" fill="none" stroke="${chart.color}" stroke-width="1.5" opacity="0.7"/>`;
                        }
                    }
                }
                yOff += ROW_H;
            });

            // Time cursor (vertical line, full height)
            html += `<line id="sparkCursor" x1="${PAD}" y1="0" x2="${PAD}" y2="${totalH}" stroke="#374151" stroke-width="1" stroke-dasharray="3 2" opacity="0.6"/>`;

            // Value dots + labels group (updated by updateSparklineCursor)
            html += '<g id="sparkValues"></g>';

            // Pre-compute per-chart valToY for cursor updates (avoids recalculating on every drag)
            const chartMeta = [];
            let metaYOff = 0;
            for (const chart of charts) {
                if (chart.section) { chartMeta.push({ section: true }); metaYOff += SECTION_H; continue; }
                const entry = { chart, yOff: metaYOff };
                if (!chart.type) {
                    const vals = hrs.map(h => h[chart.field]).map(v => v != null ? v : 0);
                    const maxV = Math.max(...vals, 0.1) * 1.15;
                    const plotBot = metaYOff + ROW_H;
                    entry.valToY = (v) => plotBot - 4 - ((v / maxV) * (PLOT_H - 8));
                }
                chartMeta.push(entry);
                metaYOff += ROW_H;
            }
            this._sparkMeta = { chartMeta, LABEL_H, PAD };

            container.setAttribute('viewBox', `0 0 ${W} ${totalH}`);
            container.setAttribute('height', totalH);
            container.innerHTML = html;

            this.updateSparklineCursor();
        },

        updateSparklineCursor() {
            const container = this.$refs.sparklines;
            const cursor = container?.querySelector('#sparkCursor');
            if (!cursor) return;
            const W = container.clientWidth || 600;
            const PAD = this._sparkMeta?.PAD || 4;
            const x = dayHourToX(this.sliderHour, W, PAD);
            cursor.setAttribute('x1', x);
            cursor.setAttribute('x2', x);

            // Update value dots + labels (fixed center position)
            const valuesGroup = container.querySelector('#sparkValues');
            if (!valuesGroup || !this._sparkMeta) return;

            const meta = this._sparkMeta;
            const hourMap = this._getHourMap();
            const curHour = hourMap[this.sliderHour];
            const fmtV = (v, d) => v != null ? (Number.isInteger(v) ? v : v.toFixed(d || 1)) : '—';
            const centerX = W / 2;

            // Time label centered above chart
            const timeStr = `${String(this.sliderHour).padStart(2, '0')}:00`;
            let vhtml = `<text x="${centerX}" y="${-2}" text-anchor="middle" dominant-baseline="auto" fill="#374151" font-size="9" font-weight="600" paint-order="stroke" stroke="white" stroke-width="3">${timeStr}</text>`;
            for (const cm of meta.chartMeta) {
                if (cm.section) continue;
                const { chart, yOff } = cm;
                const labelY = yOff + meta.LABEL_H / 2;

                if (chart.type === 'direction') {
                    const mag = curHour ? curHour[chart.zeroField] : null;
                    const dir = curHour ? curHour[chart.field] : null;
                    let label;
                    if (mag == null || mag === 0 || dir == null) {
                        label = '–';
                    } else {
                        label = `${Math.round(dir)}° ${this._dirLabel(dir)}`;
                    }
                    vhtml += `<text x="${centerX}" y="${labelY}" text-anchor="middle" dominant-baseline="central" fill="${chart.color}" font-size="9" font-weight="600" paint-order="stroke" stroke="white" stroke-width="3">${label}</text>`;
                } else {
                    const rawVal = curHour ? curHour[chart.field] : null;
                    const v = rawVal != null ? rawVal : 0;
                    const dotY = cm.valToY(v);

                    // Score rows: show percentage and use bucket color for dot
                    let dotColor = chart.color;
                    let label;
                    if (chart.scoreRow) {
                        label = rawVal != null ? Math.round(rawVal * 100) + '%' : '–';
                        if (rawVal != null) {
                            dotColor = rawVal >= 0.7 ? WC.ratingGood : rawVal >= 0.4 ? WC.ratingNeutral : WC.ratingPoor;
                        }
                    } else {
                        label = fmtV(rawVal) + ' ' + chart.unit;
                    }

                    if (rawVal != null) {
                        vhtml += `<circle cx="${x}" cy="${dotY}" r="3" fill="${dotColor}" stroke="white" stroke-width="1.5"/>`;
                    }
                    vhtml += `<text x="${centerX}" y="${labelY}" text-anchor="middle" dominant-baseline="central" fill="${dotColor}" font-size="9" font-weight="600" paint-order="stroke" stroke="white" stroke-width="3">${label}</text>`;
                }
            }
            valuesGroup.innerHTML = vhtml;
        },
    };
}
