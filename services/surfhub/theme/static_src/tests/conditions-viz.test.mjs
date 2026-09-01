import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const source = readFileSync(
    new URL("../js/conditions-viz.js", import.meta.url),
    "utf8",
);
const context = vm.createContext({
    WC: new Proxy({}, { get: (_target, property) => String(property) }),
});
vm.runInContext(
    `${source}\nglobalThis.conditionsViz = conditionsViz; globalThis.dayHourToX = dayHourToX;`,
    context,
);

const { conditionsViz, dayHourToX } = context;

function assertClose(actual, expected) {
    assert.ok(Math.abs(actual - expected) < 1e-9, `${actual} != ${expected}`);
}

function firstIntervalGeometry(html) {
    const match = html.match(
        /data-highlight="interval" x="([^"]+)"[^>]+width="([^"]+)"/,
    );
    assert.ok(match, "expected an interval highlight");
    return { x: Number(match[1]), width: Number(match[2]) };
}

function makeSvg(width = 600) {
    return {
        clientWidth: width,
        innerHTML: "",
        querySelector: () => null,
        setAttribute: () => {},
    };
}

function makeData(highlights) {
    return {
        highlights,
        hours: [
            { hour: 12, sea_level: 0.1, swell_height: 1, wind_direction: 90, wind_speed: 10 },
            { hour: 23, sea_level: 0.2, swell_height: 2, wind_direction: 180, wind_speed: 12 },
        ],
        now_hour: 12,
        prefs: {},
        sunrise_hour: 6,
        sunset_hour: 18,
        tide: [
            { hour: 12, height: 0.1 },
            { hour: 23, height: 0.2 },
        ],
        units: {},
    };
}

test("maps the complete civil day to one coordinate domain", () => {
    assert.equal(dayHourToX(0, 600, 25), 25);
    assert.equal(dayHourToX(12, 600, 25), 300);
    assertClose(dayHourToX(23, 600, 25), 552.0833333333333);
    assert.equal(dayHourToX(24, 600, 25), 575);
    assert.equal(dayHourToX(25, 600, 25), 575);
});

test("aligns tide ticks, point markers, and midnight intervals", () => {
    const component = conditionsViz(makeData([
        { startHour: 0, endHour: null, color: "red" },
        { startHour: 12, endHour: null, color: "red" },
        { startHour: 23, endHour: null, color: "red" },
        { startHour: 23, endHour: 24, color: "red" },
        { startHour: 13, endHour: 12, color: "red" },
        { startHour: null, endHour: null, color: "red" },
        { startHour: "", endHour: null, color: "red" },
    ]));
    const svg = makeSvg();
    component.$refs = { timeSlider: svg };

    component.renderTimeSlider();

    assert.match(svg.innerHTML, /data-time-tick="12" x1="300"/);
    assert.match(svg.innerHTML, /<path d="M 300,/);
    assert.match(svg.innerHTML, /<rect x="162\.5" y="0" width="275"/);
    assert.match(svg.innerHTML, /data-highlight="point" x1="25"/);
    assert.match(svg.innerHTML, /data-highlight="point" x1="300"/);
    assert.match(svg.innerHTML, /data-highlight="point" x1="552\.0833333333334"/);
    assert.equal(svg.innerHTML.match(/data-highlight="point"/g)?.length, 3);
    const interval = firstIntervalGeometry(svg.innerHTML);
    assertClose(interval.x, dayHourToX(23, 600, 25));
    assertClose(interval.width, dayHourToX(24, 600, 25) - interval.x);
    assert.doesNotMatch(svg.innerHTML, /width="-/);
});

test("aligns the tide slider cursor with its selected hour", () => {
    const component = conditionsViz(makeData([]));
    const attributes = {};
    const sun = {
        setAttribute: (name, value) => { attributes[name] = Number(value); },
    };
    const svg = makeSvg();
    svg.querySelector = (selector) => selector === "#sunDot" ? sun : null;
    component.$refs = { timeSlider: svg };

    component.renderTimeSlider();

    assert.equal(attributes.cx, dayHourToX(12, 600, 25));
});

test("uses the same domain for pointer inversion", () => {
    const component = conditionsViz(makeData([]));
    const element = {
        getBoundingClientRect: () => ({ left: 0, width: 600 }),
    };
    const paddingFraction = 25 / 600;

    for (const hour of [0, 12, 23]) {
        const clientX = dayHourToX(hour, 600, 25);
        assert.equal(
            component._pointerToHour({ clientX }, element, paddingFraction),
            hour,
        );
    }
    assert.equal(
        component._pointerToHour({ clientX: 575 }, element, paddingFraction),
        23,
    );
});

test("aligns sparkline data, markers, intervals, and cursor", () => {
    const component = conditionsViz(makeData([
        { startHour: 12, endHour: null, color: "red" },
        { startHour: 23, endHour: 24, color: "red" },
    ]));
    const svg = makeSvg();
    component.$refs = { sparklines: svg };

    component.renderSparklines();

    assert.match(svg.innerHTML, /<path d="M 300,/);
    assert.match(svg.innerHTML, /data-highlight="point" x1="300"/);
    assert.match(svg.innerHTML, /data-direction-hour="12"><line[^>]+x2="300"/);
    const interval = firstIntervalGeometry(svg.innerHTML);
    assertClose(interval.x, dayHourToX(23, 600, 4));
    assertClose(interval.width, dayHourToX(24, 600, 4) - interval.x);

    let cursorX = null;
    svg.querySelector = (selector) => selector === "#sparkCursor"
        ? { setAttribute: (_name, value) => { cursorX = value; } }
        : null;
    component.sliderHour = 23;
    component.updateSparklineCursor();

    assert.equal(cursorX, dayHourToX(23, 600, 4));
});
