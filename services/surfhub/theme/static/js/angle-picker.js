/**
 * LeafletAnglePicker - Reusable angle range picker for Leaflet maps
 *
 * Displays directional windows (swell/wind) on a Leaflet map as colored wedges
 * Supports both editable (with draggable handles) and readonly display modes
 */
class LeafletAnglePicker {
    constructor(map, center, options = {}) {
        this.map = map;
        this.center = center; // [lat, lng]
        this.options = {
            mode: options.mode || 'readonly', // 'editable' or 'readonly'
            swellColor: options.swellColor || '#ef4444',
            windColor: options.windColor || '#3b82f6',
            swellRadius: options.swellRadius || 3, // km
            windRadius: options.windRadius || 2.5, // km
            onUpdate: options.onUpdate || null, // callback(type, min, max)
            ...options
        };

        this.currentMode = 'swell'; // 'swell', 'wind', or 'both'
        this.swellOverlay = null;
        this.windOverlay = null;
        this.swellHandles = { min: null, max: null };
        this.windHandles = { min: null, max: null };
        this.swellAngles = { min: 0, max: 90 };
        this.windAngles = { min: 0, max: 90 };
        this._legendControl = null;
        this._hasSwellWindow = false;
        this._hasWindWindow = false;
    }

    /**
     * Initialize swell window on the map
     */
    addSwellWindow(minAngle, maxAngle) {
        this.swellAngles = { min: minAngle, max: maxAngle };
        this._hasSwellWindow = true;
        this._refreshSwellOverlay();
        this._updateLegend();
    }

    /**
     * Initialize wind window on the map
     */
    addWindWindow(minAngle, maxAngle) {
        this.windAngles = { min: minAngle, max: maxAngle };
        this._hasWindWindow = true;
        this._refreshWindOverlay();
        this._updateLegend();
    }

    /**
     * Set display mode (which windows to show)
     */
    setMode(mode) {
        this.currentMode = mode;
        this._updateVisibility();
    }

    /**
     * Update angles programmatically
     */
    updateAngles(type, min, max) {
        if (type === 'swell') {
            this.swellAngles = { min, max };
            this._refreshSwellOverlay();
        } else if (type === 'wind') {
            this.windAngles = { min, max };
            this._refreshWindOverlay();
        }
    }

    /**
     * Clean up all overlays and handles
     */
    destroy() {
        if (this.swellOverlay) this.map.removeLayer(this.swellOverlay);
        if (this.windOverlay) this.map.removeLayer(this.windOverlay);
        if (this.swellHandles.min) this.map.removeLayer(this.swellHandles.min);
        if (this.swellHandles.max) this.map.removeLayer(this.swellHandles.max);
        if (this.windHandles.min) this.map.removeLayer(this.windHandles.min);
        if (this.windHandles.max) this.map.removeLayer(this.windHandles.max);
        if (this._legendControl) {
            this.map.removeControl(this._legendControl);
            this._legendControl = null;
        }
    }

    // ========== Private Methods ==========

    _updateLegend() {
        if (!this._hasSwellWindow && !this._hasWindWindow) return;

        if (this._legendControl) {
            this.map.removeControl(this._legendControl);
        }

        const self = this;
        const Legend = L.Control.extend({
            options: { position: 'bottomright' },
            onAdd: function() {
                const div = L.DomUtil.create('div', 'leaflet-angle-picker-legend');
                div.style.cssText = 'background:white;padding:6px 10px;border-radius:4px;box-shadow:0 1px 4px rgba(0,0,0,0.3);font-size:12px;line-height:1.6;';
                let html = '';
                if (self._hasSwellWindow) {
                    html += '<div style="display:flex;align-items:center;gap:6px;">' +
                        '<span style="display:inline-block;width:14px;height:14px;border-radius:2px;background:rgba(239,68,68,0.35);border:1px solid ' + self.options.swellColor + ';"></span>' +
                        '<span>Swell</span></div>';
                }
                if (self._hasWindWindow) {
                    html += '<div style="display:flex;align-items:center;gap:6px;">' +
                        '<span style="display:inline-block;width:14px;height:14px;border-radius:2px;background:rgba(59,130,246,0.35);border:1px solid ' + self.options.windColor + ';"></span>' +
                        '<span>Wind</span></div>';
                }
                div.innerHTML = html;
                return div;
            }
        });

        this._legendControl = new Legend();
        this._legendControl.addTo(this.map);
    }

    _refreshSwellOverlay() {
        if (this.swellOverlay) this.map.removeLayer(this.swellOverlay);
        if (this.swellHandles.min) this.map.removeLayer(this.swellHandles.min);
        if (this.swellHandles.max) this.map.removeLayer(this.swellHandles.max);

        this.swellOverlay = this._createAngleOverlay(
            this.swellAngles.min,
            this.swellAngles.max,
            this.options.swellColor,
            this.options.swellRadius
        );

        if (this.options.mode === 'editable') {
            this.swellHandles.min = this._createDraggableHandle(
                this.swellAngles.min,
                this.options.swellColor,
                this.options.swellRadius,
                true,
                'min'
            );
            this.swellHandles.max = this._createDraggableHandle(
                this.swellAngles.max,
                this.options.swellColor,
                this.options.swellRadius,
                true,
                'max'
            );
        }

        this._updateVisibility();
    }

    _refreshWindOverlay() {
        if (this.windOverlay) this.map.removeLayer(this.windOverlay);
        if (this.windHandles.min) this.map.removeLayer(this.windHandles.min);
        if (this.windHandles.max) this.map.removeLayer(this.windHandles.max);

        this.windOverlay = this._createAngleOverlay(
            this.windAngles.min,
            this.windAngles.max,
            this.options.windColor,
            this.options.windRadius
        );

        if (this.options.mode === 'editable') {
            this.windHandles.min = this._createDraggableHandle(
                this.windAngles.min,
                this.options.windColor,
                this.options.windRadius,
                false,
                'min'
            );
            this.windHandles.max = this._createDraggableHandle(
                this.windAngles.max,
                this.options.windColor,
                this.options.windRadius,
                false,
                'max'
            );
        }

        this._updateVisibility();
    }

    _updateVisibility() {
        // Swell visibility
        if (this.swellOverlay) {
            if (this.currentMode === 'swell' || this.currentMode === 'both') {
                this.swellOverlay.addTo(this.map);
                if (this.swellHandles.min) this.swellHandles.min.addTo(this.map);
                if (this.swellHandles.max) this.swellHandles.max.addTo(this.map);
            } else {
                this.map.removeLayer(this.swellOverlay);
                if (this.swellHandles.min) this.map.removeLayer(this.swellHandles.min);
                if (this.swellHandles.max) this.map.removeLayer(this.swellHandles.max);
            }
        }

        // Wind visibility
        if (this.windOverlay) {
            if (this.currentMode === 'wind' || this.currentMode === 'both') {
                this.windOverlay.addTo(this.map);
                if (this.windHandles.min) this.windHandles.min.addTo(this.map);
                if (this.windHandles.max) this.windHandles.max.addTo(this.map);
            } else {
                this.map.removeLayer(this.windOverlay);
                if (this.windHandles.min) this.map.removeLayer(this.windHandles.min);
                if (this.windHandles.max) this.map.removeLayer(this.windHandles.max);
            }
        }
    }

    _createAngleOverlay(minAngle, maxAngle, color, radiusKm) {
        // Calculate arc points using compass bearings
        const points = [];
        points.push(this.center); // Start at center

        let angle = minAngle;
        const step = 5;
        let iterations = 0;
        const maxIterations = 100;

        // Draw from min to max angle (compass bearing)
        while (iterations < maxIterations) {
            const rad = angle * Math.PI / 180;
            const dx = radiusKm * Math.sin(rad);
            const dy = radiusKm * Math.cos(rad);

            // Calculate new lat/lng (approximate for small distances)
            const newLat = this.center[0] + (dy / 111); // 1 degree latitude ≈ 111 km
            const newLng = this.center[1] + (dx / (111 * Math.cos(this.center[0] * Math.PI / 180)));

            points.push([newLat, newLng]);

            // Check if we've reached maxAngle
            if (minAngle < maxAngle) {
                if (angle >= maxAngle) break;
                angle += step;
                if (angle > 360) angle -= 360;
            } else {
                // Wraparound case (e.g., 315° to 45°)
                angle += step;
                if (angle > 360) angle -= 360;
                if (angle >= maxAngle && angle < minAngle) break;
            }

            iterations++;
        }

        points.push(this.center); // Close the shape

        return L.polygon(points, {
            color: color,
            fillColor: color,
            fillOpacity: 0.2,
            weight: 2
        });
    }

    _createDraggableHandle(angle, color, radiusKm, isSwellHandle, handleType) {
        // Convert compass bearing to position: North = 0°, East = 90°, etc.
        const rad = angle * Math.PI / 180;
        const dx = radiusKm * Math.sin(rad);
        const dy = radiusKm * Math.cos(rad);

        const lat = this.center[0] + (dy / 111);
        const lng = this.center[1] + (dx / (111 * Math.cos(this.center[0] * Math.PI / 180)));

        // Use regular marker with custom icon (supports draggable)
        const handleIcon = L.divIcon({
            className: 'angle-handle',
            html: `<div style="width: 20px; height: 20px; background-color: ${color}; border: 3px solid white; border-radius: 50%; box-shadow: 0 2px 4px rgba(0,0,0,0.3); cursor: move;"></div>`,
            iconSize: [20, 20],
            iconAnchor: [10, 10]
        });

        const marker = L.marker([lat, lng], {
            icon: handleIcon,
            draggable: true
        });

        marker.on('drag', (e) => {
            const handlePos = e.target.getLatLng();
            const dxKm = (handlePos.lng - this.center[1]) * (111 * Math.cos(this.center[0] * Math.PI / 180));
            const dyKm = (handlePos.lat - this.center[0]) * 111;

            // Convert to compass bearing: North = 0°, East = 90°, South = 180°, West = 270°
            let newAngle = Math.atan2(dxKm, dyKm) * 180 / Math.PI;
            if (newAngle < 0) newAngle += 360;
            newAngle = Math.round(newAngle);

            // Update internal state
            if (isSwellHandle) {
                if (handleType === 'min') {
                    this.swellAngles.min = newAngle;
                } else {
                    this.swellAngles.max = newAngle;
                }
                this._updateSwellOverlayShape();
            } else {
                if (handleType === 'min') {
                    this.windAngles.min = newAngle;
                } else {
                    this.windAngles.max = newAngle;
                }
                this._updateWindOverlayShape();
            }

            // Call callback if provided
            if (this.options.onUpdate) {
                const type = isSwellHandle ? 'swell' : 'wind';
                const angles = isSwellHandle ? this.swellAngles : this.windAngles;
                this.options.onUpdate(type, angles.min, angles.max);
            }
        });

        marker.on('dragend', (e) => {
            // Snap handle back to correct radius after drag
            const handlePos = e.target.getLatLng();
            const dxKm = (handlePos.lng - this.center[1]) * (111 * Math.cos(this.center[0] * Math.PI / 180));
            const dyKm = (handlePos.lat - this.center[0]) * 111;

            // Convert to compass bearing
            let finalAngle = Math.atan2(dxKm, dyKm) * 180 / Math.PI;
            if (finalAngle < 0) finalAngle += 360;
            finalAngle = Math.round(finalAngle);

            // Calculate correct position at radiusKm distance
            const finalRad = finalAngle * Math.PI / 180;
            const finalDx = radiusKm * Math.sin(finalRad);
            const finalDy = radiusKm * Math.cos(finalRad);
            const finalLat = this.center[0] + (finalDy / 111);
            const finalLng = this.center[1] + (finalDx / (111 * Math.cos(this.center[0] * Math.PI / 180)));

            marker.setLatLng([finalLat, finalLng]);

            // Update internal state
            if (isSwellHandle) {
                if (handleType === 'min') {
                    this.swellAngles.min = finalAngle;
                } else {
                    this.swellAngles.max = finalAngle;
                }
                this._updateSwellOverlayShape();
            } else {
                if (handleType === 'min') {
                    this.windAngles.min = finalAngle;
                } else {
                    this.windAngles.max = finalAngle;
                }
                this._updateWindOverlayShape();
            }

            // Call callback if provided
            if (this.options.onUpdate) {
                const type = isSwellHandle ? 'swell' : 'wind';
                const angles = isSwellHandle ? this.swellAngles : this.windAngles;
                this.options.onUpdate(type, angles.min, angles.max);
            }
        });

        return marker;
    }

    _updateSwellOverlayShape() {
        if (this.swellOverlay) {
            this.map.removeLayer(this.swellOverlay);
        }
        this.swellOverlay = this._createAngleOverlay(
            this.swellAngles.min,
            this.swellAngles.max,
            this.options.swellColor,
            this.options.swellRadius
        );
        if (this.currentMode === 'swell' || this.currentMode === 'both') {
            this.swellOverlay.addTo(this.map);
        }
    }

    _updateWindOverlayShape() {
        if (this.windOverlay) {
            this.map.removeLayer(this.windOverlay);
        }
        this.windOverlay = this._createAngleOverlay(
            this.windAngles.min,
            this.windAngles.max,
            this.options.windColor,
            this.options.windRadius
        );
        if (this.currentMode === 'wind' || this.currentMode === 'both') {
            this.windOverlay.addTo(this.map);
        }
    }

    /**
     * Get formatted angle range string
     */
    getAngleRangeString(type) {
        const angles = type === 'swell' ? this.swellAngles : this.windAngles;
        const size = ((angles.max - angles.min + 360) % 360);
        return `${angles.min}° - ${angles.max}° (${size}° window)`;
    }
}

// Export for use in other scripts
if (typeof window !== 'undefined') {
    window.LeafletAnglePicker = LeafletAnglePicker;
}
