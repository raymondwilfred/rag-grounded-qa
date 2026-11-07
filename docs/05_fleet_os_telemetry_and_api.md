# AeroPulse Fleet Operating System (AP-FOS) Telemetry & REST/gRPC API Reference
**Document Identifier:** AP-ENG-API-v4.2  
**Classification:** Software Interface Control Document (ICD)  
**Effective Date:** February 18, 2026  
**Revision:** 4.2.9  

---

## 1. AP-FOS Software Architecture & Security Paradigm

The **AeroPulse Flight Operating System (AP-FOS v4.2)** exposes a dual REST and gRPC API suite enabling automated fleet coordination, flight trajectory reservation, telemetry streaming, and remote command dispatch.

### 1.1 Authentication & Authorization Matrix
All programmatic requests to the drone fleet gateway or individual onboard edge computers require cryptographically verified bearer tokens:
- **Authorization Header Scheme:** `PulseBearer <JSON_WEB_TOKEN>`
- **Token Validity Window:** Tokens must be refreshed every 900 seconds (15 minutes).
- **Public Key Cryptography:** Elliptic curve signatures using curve `Ed25519`. The fleet gateway rejects any token signed with legacy RSA keys with status `HTTP 401 Unauthorized` and payload `AUTH_INVALID_CURVE`.
- **RBAC Roles:**
  - `FLEET_OPERATOR`: Mission assignment, flight corridor reservations, waypoint dispatch.
  - `PAYLOAD_SPECIALIST`: Gimbal slew control, zoom activation, thermal palette selection.
  - `SAFETY_OVERRIDE_ADMIN`: Emergency engine cutoff, pyro parachute activation, geofence override.

---

## 2. Real-Time Telemetry Streaming

### 2.1 Heartbeat Telemetry Packet Schema
Drones broadcast a 20 Hz heartbeat telemetry stream over gRPC or binary UDP packet sockets. The canonical JSON-equivalent representation is defined below:

```json
{
  "drone_id": "AP-1200-DELTA-09",
  "timestamp_utc_ns": 1771459200000000000,
  "flight_status": {
    "state": "STATE_IN_FLIGHT_PATROL",
    "safety_level": 0,
    "armed": true,
    "current_altitude_agl_m": 62.4,
    "ground_speed_mps": 14.8,
    "heading_deg": 274.5,
    "vertical_climb_rate_mps": 0.05
  },
  "power_subsystem": {
    "pack_voltage_v": 46.8,
    "total_current_a": 34.2,
    "state_of_charge_pct": 74.5,
    "cell_voltage_delta_v": 0.04,
    "pack_temperature_c": 33.2
  },
  "failsafe_status": {
    "gnss_dop": 0.85,
    "pulse_sync_rssi_dbm": -68,
    "parachute_squib_armed": true,
    "parachute_deploy_lock_engaged": false
  }
}
```

---

## 3. Core REST API Endpoints

### 3.1 Corridor Flight Reservation
- **Endpoint:** `POST /api/v4/airspace/corridor/reserve`
- **Description:** Pre-clears an airspace 4D polygonal cylinder between waypoints with conflict detection against other autonomous airframes.
- **Request Headers:**
  - `Content-Type: application/json`
  - `Authorization: PulseBearer eyJhbGciOiJFZERTQ...`
- **Request Payload:**
```json
{
  "requestor_drone_id": "AP-1200-DELTA-09",
  "origin_dock_id": "DOCK-TX900-NORTH-01",
  "destination_dock_id": "DOCK-TX900-SOUTH-04",
  "corridor_radius_m": 25.0,
  "nominal_speed_mps": 16.0,
  "min_altitude_agl_m": 50.0,
  "max_altitude_agl_m": 80.0,
  "departure_time_iso8601": "2026-03-01T14:30:00Z",
  "expected_duration_s": 780
}
```
- **Response `201 Created`:**
```json
{
  "reservation_id": "CORRIDOR-RES-9824-B",
  "status": "CONFIRMED",
  "deconfliction_hash": "a4f89d3e8c2b7e1104",
  "authorized_ceiling_m": 80.0,
  "active_notams_count": 0
}
```

### 3.2 Automated Docking Induction Handshake
- **Endpoint:** `POST /api/v4/fleet/dock/engage`
- **Request Payload:**
```json
{
  "drone_id": "AP-1200-DELTA-09",
  "dock_id": "DOCK-TX900-NORTH-01",
  "firmware_hash": "sha256:7b1e4a908f...",
  "current_bms_soc_pct": 18.2,
  "request_fast_charge": true
}
```
- **Response `200 OK`:**
```json
{
  "dock_status": "READY_FOR_TOUCHDOWN",
  "ir_beacon_state": "ACTIVE_120HZ",
  "resonant_inverter_status": "STANDBY",
  "coolant_pressure_bar": 1.85,
  "assigned_docking_cradle": "CRADLE_BAY_1"
}
```

---

## 4. Standardized System Error Codes Reference

The following table documents the authoritative AP-FOS v4.2 error codes returned across the telemetry bus and REST endpoints:

| Error Code String | Hex Identifier | Severity | Underlying Trigger Cause | Recommended Resolution Action |
| :--- | :--- | :--- | :--- | :--- |
| `ERR_IONOSPHERE_DEGRADATION` | `0x0E14` | Level 2 | Solar flare / severe atmospheric scintillation causing GNSS carrier-phase slip. | Switch immediately to visual odometry (VIO) and terrestrial beacons. |
| `ERR_ROTOR_ESC_DESYNC` | `0x0F48` | Level 3 | Commutation timing slip between motor stator back-EMF and inverter gate switching. | ESC initiates high-frequency stator magnetic reset (120 ms). If unresolved, execute motor idle and throttle up paired coaxial partner. |
| `ERR_DOCK_THERMAL_RUNAWAY` | `0x11A0` | Level 4 | Coolant return temp \(\ge 48.5^\circ\text{C}\) or cell temperature \(\ge 46.0^\circ\text{C}\) during inductive power transfer. | Instantaneous drop of wireless charging current to 0A; open dock ventilation louvers and flush Fluorocool-72 loop at maximum pump displacement. |
| `ERR_GEOFENCE_HARD_BREACH` | `0x13F2` | Level 4 | Physical boundary violation beyond the 15-meter soft geofence buffer. | Reverse pitch braking, climb/descend to 45m deconfliction altitude, emit Band A broadcast, initiate controlled RTB after 30s. |
| `ERR_PAYLOAD_OVERWEIGHT` | `0x17B8` | Level 1 | Attached payload exceeds chassis certified mass limit (3.85 kg on Tier-2 AP-1200). | Refuse pre-flight motor arming. Disarm ESCs and flag payload weight log. |
| `ERR_BATT_CELL_IMBALANCE` | `0x192C` | Level 3 | Individual cell voltage variance exceeding 0.28 V under load. | Terminate mission trajectory; command autonomous RTB to nearest base station. |
| `ERR_PARACHUTE_DEPLOY_LOCKED` | `0x1B80` | Level 4 | Pyrotechnic squib activation requested while forward velocity exceeds 14.2 m/s. | Autopilot commands emergency aerodynamic pitch-up flare to drop velocity below 14.2 m/s before triggering squib. |

