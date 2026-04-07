/**
 * Chart color tokens — single source of truth for JS visualizations.
 * Matching CSS tokens defined in styles.css @theme.
 *
 * Weather colors:
 *   swell     blue-600    #2563eb   Primary swell
 *   swell-2nd blue-400    #60a5fa   Secondary swell
 *   wind      teal-500    #14b8a6   Wind / gusts
 *   tide      amber-500   #f59e0b   Tide / sea level
 *
 * Rating bucket colors (color-blind friendly, purple-grey-green):
 *   favorite  emerald-700 #047857
 *   good      emerald-500 #10b981
 *   neutral   gray-400    #9ca3af
 *   poor      violet-500  #8b5cf6
 *   unrated   blue-500    #3b82f6
 */
const WC = (function () {
    const swell = '#2563eb';
    const swell2nd = '#60a5fa';
    const wind = '#14b8a6';
    const tide = '#f59e0b';

    // Rating bucket colors
    const ratingFavorite = '#047857';
    const ratingGood = '#10b981';
    const ratingNeutral = '#9ca3af';
    const ratingPoor = '#8b5cf6';
    const ratingUnrated = '#3b82f6';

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
        tide,

        // Opacity variants for SVG/canvas rendering
        swellLight:  rgba(swell, 0.35),
        swellFill:   rgba(swell, 0.12),
        swellBorder: rgba(swell, 0.5),
        windLight:   rgba(wind, 0.35),
        windFill:    rgba(wind, 0.12),
        windBorder:  rgba(wind, 0.5),
        tideLight:   rgba(tide, 0.35),
        tideFill:    rgba(tide, 0.12),
        tideBorder:  rgba(tide, 0.5),

        // Best-range colors — variable-specific so mixed plots stay readable
        bestSwellLine: rgba(swell, 0.7),
        bestSwellFill: rgba(swell, 0.1),
        bestWindLine:  rgba(wind, 0.7),
        bestWindFill:  rgba(wind, 0.1),
        bestTideLine:  rgba(tide, 0.7),
        bestTideFill:  rgba(tide, 0.1),

        // Rating bucket colors
        ratingFavorite,
        ratingGood,
        ratingNeutral,
        ratingPoor,
        ratingUnrated,

        // Forecast score thresholds (0-1 scale)
        scoreGoodThreshold: 0.7,
        scoreFairThreshold: 0.4,

        rgba,
    };
})();
