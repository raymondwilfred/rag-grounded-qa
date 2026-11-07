# AeroPulse Scheduled Maintenance, Diagnostics & Overhaul Procedures
**Document Identifier:** AP-MAINT-PROC-v4.2  
**Classification:** Depot-Level Maintenance Specification  
**Effective Date:** March 01, 2026  
**Revision:** 4.2.3  

---

## 1. Maintenance Philosophy & Continuous Health Monitoring

The AeroPulse platform implements condition-based predictive maintenance combined with rigorous flight-hour interval inspections. Onboard accelerometers, motor back-EMF sensors, and thermal monitors continuously build a prognostic health management (PHM) index.

When preventative maintenance windows are breached, the AP-FOS operating system automatically locks the airframe from autonomous flight scheduling, transitioning the drone’s operational registry to status `MAINTENANCE_REQUIRED_LOCK`.

---

## 2. Flight Hour Inspection Tiers & Intervals

The scheduled maintenance program for the Tier-2 AP-1200 chassis is structured across three recurring service intervals:
- **Tier-A Inspection (Every 50 Flight Hours / Monthly):** Field-level visual inspection, rotor blade leading-edge check, clean optical lenses with reagent-grade isopropyl alcohol (IPA 99.8%), verify dry-break hydraulic poppet seals.
- **Tier-B Overhaul (Every 150 Flight Hours / Quarterly):** Non-destructive testing (NDT), torque verification on all structural titanium fasteners, recalibration of 3-axis IMU and laser rangefinder, clean and lubricate docking scissor rails.
- **Tier-C Depot-Level Refurbishment (Every 450 Flight Hours / Annual):** Full airframe disassembly, mandatory motor bearing replacement, carbon composite ultrasonic delamination inspection, pyrotechnic squib replacement.

---

## 3. Structural Fastener Torque Matrix & Lubricants

During any assembly or re-torque procedure, technicians must utilize calibrated digital torque wrenches adhering to the following fastener specifications:

| Component Assembly | Fastener Type | Thread Specification | Certified Torque Value | Threadlocking Compound Required |
| :--- | :--- | :--- | :--- | :--- |
| **Rotor Blade Hub Clamps** | Grade 5 Titanium | M4 \(\times\) 0.70 mm | **3.85 N\(\cdot\)m \(\pm 0.15\)** | Loctite 243 (Medium Strength Blue) |
| **Arm Quick-Release Collars** | 7075-T6 Aluminum | M5 \(\times\) 0.80 mm | **5.40 N\(\cdot\)m \(\pm 0.20\)** | Loctite 222 (Low Strength Purple) |
| **Motor Stator Base Plate** | Grade 5 Titanium | M3 \(\times\) 0.50 mm | **2.20 N\(\cdot\)m \(\pm 0.10\)** | Loctite 243 (Medium Strength Blue) |
| **PIS-B4 Gimbal Interface** | 316 Stainless Steel | M3 \(\times\) 0.50 mm | **1.85 N\(\cdot\)m \(\pm 0.08\)** | Loctite 243 (Medium Strength Blue) |
| **DockStation-TX900 Centering Scissor**| Hardened Steel | M8 \(\times\) 1.25 mm | **18.50 N\(\cdot\)m \(\pm 0.50\)** | Loctite 271 (High Strength Red) |

### 3.1 Certified Lubricants
- **Robotic Centering Cradle Lead Screws:** Krytox GPL-205 perfluoropolyether grease (temperature range -36°C to +204°C). Under no circumstances should petroleum-based grease be used, as it causes degradation of the EPDM elastomeric seals.
- **Motor Bearings:** Ceramic hybrid bearings pre-packed with Klüberplex BEM 34-132 synthetic hydrocarbon grease.

---

## 4. Motor Bearing Replacement & Non-Destructive Testing (NDT)

### 4.1 Mandatory 450-Hour Motor Bearing Replacement
Due to high continuous rotational speeds and gyroscopic moment loads, the ceramic hybrid ball bearings within the AP-TorqMaster 4815 brushless motors have a strict, non-negotiable operational retirement lifespan:
- **Mandatory Bearing Retirement Lifespan:** **Exactly 450 flight hours**.
- Even if spectral vibration analysis indicates nominal balance, bearings that reach 450 operating hours must be pressed out using hydraulic extraction tool AP-Tool-Press-04 and replaced with brand-new certified AP-Bear-6800 ceramic hybrid units.
- Operating an AP-1200 motor beyond 450 flight hours on unserviced bearings voids the manufacturer airworthiness warranty and triggers error `WARN_BEARING_LIFESPAN_EXCEEDED`.

### 4.2 Rotor Blade Eddy-Current & Tap Testing
Rotor blades are subjected to Eddy-current testing to detect sub-surface composite micro-cracking and resin fatigue:
1. Technicians scan the blade root attachment lug using a 500 kHz high-frequency differential surface probe.
2. Any impedance phase angle deviation exceeding \(14.5^\circ\) indicates micro-fractures in the carbon fibers; such blades are permanently marked `SCRAP_CONDEMNED` and sliced in half to prevent reuse.

---

## 5. Battery Pack Retirement & Degradation Criteria

The AP-CellPack B620 high-energy lithium-silicon pouch battery pack is monitored by the onboard BMS across every charge and discharge cycle.

### 5.1 Retirement & Scrapping Thresholds
A battery pack must be immediately decommissioned and transferred to an authorized lithium recycling facility if any of the following four criteria are met:
1. **Capacity Loss at Cycle 600:** The measured full-charge discharge capacity falls below **81.5% of nominal rated capacity (i.e. less than 18,337 mAh)** at or before **Cycle 600**.
2. **Internal Resistance Spike:** Total pack internal AC impedance at 1 kHz exceeds **42 m\(\Omega\)** (nominal fresh pack impedance: \(14.2\text{ m}\Omega\)).
3. **Pouch Swelling Thickness:** Physical thickness of the composite pack enclosure increases by more than **2.8 mm** measured across the center gauge point (indicating pouch gas generation and delamination).
4. **Thermal Dissipation Delta:** Cell temperature differential between any two cells in the 12S stack exceeds **7.5°C** during a 2.0C continuous bench discharge test.

### 5.2 Battery Disposal Protocol
Prior to decommissioning, retired packs must be immersed in a 5% sodium chloride (NaCl) saline aqueous solution for 72 hours until pack terminal potential drops below 0.5 V, preventing accidental energetic thermal runaway during transport.

