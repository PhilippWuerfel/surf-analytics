/**
 * Weather color tokens — single source of truth for JS visualizations.
 * Matching CSS tokens defined in styles.css @theme (--color-swell, --color-wind).
 *
 *   swell     blue-500  #3b82f6   Primary swell
 *   swell-2nd blue-300  #93c5fd   Secondary swell
 *   wind      teal-500  #14b8a6   Wind / gusts
 */
const WC = (function () {
    const swell = '#3b82f6';
    const swell2nd = '#93c5fd';
    const wind = '#14b8a6';

    function hexToRgb(hex) {
        const n = parseInt(hex.replace('#', ''), 16);
        return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
    }

    function rgba(hex, alpha) {
        const [r, g, b] = hexToRgb(hex);
        return `rgba(${r}, ${g}, ${b}, ${alpha})`;
    }

    return {
        swell,
        swell2nd,
        wind,

        // Opacity variants for SVG/canvas rendering
        swellLight:  rgba(swell, 0.35),
        swellFill:   rgba(swell, 0.12),
        swellBorder: rgba(swell, 0.5),
        windLight:   rgba(wind, 0.35),
        windFill:    rgba(wind, 0.12),
        windBorder:  rgba(wind, 0.5),

        // Best-range colors — variable-specific so mixed plots stay readable
        bestSwellLine: rgba(swell, 0.7),
        bestSwellFill: rgba(swell, 0.1),
        bestWindLine:  rgba(wind, 0.7),
        bestWindFill:  rgba(wind, 0.1),

        rgba,
    };
})();
