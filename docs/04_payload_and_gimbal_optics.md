# AeroPulse Payload Bay Interfaces & Optical Sensor Systems
**Document Identifier:** AP-ENG-PAYLOAD-v4.2  
**Classification:** Subsystem Engineering Specification  
**Effective Date:** February 10, 2026  
**Revision:** 4.2.5  

---

## 1. Modular Payload Bay Architecture (Payload Interface Spec PIS-B4)

The AeroPulse platform supports hot-swappable sensor and mission payloads through the standardized **Payload Interface Specification v4 (PIS-B4)** mechanical and electrical coupling system.

The PIS-B4 architecture decouples airframe avionics from sensitive mission instruments, providing galvanic isolation, regulated power conditioning, dynamic inertial compensation, and unified serialization protocols.

### 1.1 Mechanical Mount & Weight Limitations
The physical payload interface consists of a four-point circular bayonet mount constructed of titanium-coated 7075-T6 aluminum:
- **Maximum Allowable Payload Mass (Tier-1 Chassis):** 1.45 kg.
- **Maximum Allowable Payload Mass (Tier-2 Chassis AP-1200):** **3.85 kg**. Exceeding 3.85 kg shifts the airframe center of gravity (CG) forward beyond the 12 mm stability margin and causes the flight controller to refuse takeoff with error `ERR_PAYLOAD_OVERWEIGHT`.
- **Maximum Allowable Payload Mass (Tier-3 Chassis):** 8.50 kg.
- **Vibration Dampening Core:** The payload interface plate is mounted on four silicone-elastomer fluid-filled isolators with resonant damping tuned to absorb motor mechanical vibration frequencies between 140 Hz and 320 Hz.

### 1.2 Electrical and Communication Bus
The PIS-B4 connector utilizes a hermetically sealed 32-pin gold-plated circular receptacle delivering:
- **Power Bus A:** Unregulated direct battery bus (36.0 V – 50.4 V) at up to 15.0 A continuous.
- **Power Bus B:** Precision-regulated low-noise 12.0 V DC (ripple < 15 mV peak-to-peak) at up to 6.0 A, designated for sensitive cryogenic chillers and optical encoders.
- **Digital Bus 1:** PCI Express (PCIe Gen 3, 2-lane) delivering up to 16 Gbps raw data throughput directly into the AP-FOS vision processor.
- **Digital Bus 2:** Dual CAN-FD channels (1 Mbit/s and 5 Mbit/s) carrying gimbal angle commands, lens zoom positions, and calibration handshakes.
- **Digital Bus 3:** Gigabit Ethernet (1000BASE-T1) interface carrying RTSP/WebRTC encoded video streams.

---

## 2. Tri-Sensor Gimbal Turret (AP-Gimbal-TX3)

The standard surveillance and inspection payload for the Tier-2 AP-1200 chassis is the **AP-Gimbal-TX3** tri-axis stabilized optical turret.

### 2.1 Optical & Thermal Sensor Specifications
1. **Primary Visible Daylight Sensor:**
   - Sensor Model: Sony IMX586 1/2-inch back-illuminated CMOS sensor.
   - Resolution: 48 Megapixels (8000 \(\times\) 6000 pixels).
   - Optical Zoom: Continuous 30\(\times\) motorized optical zoom lens (focal length 4.3 mm to 129 mm, aperture f/1.6 to f/4.7).
   - Digital Zoom: Up to 12\(\times\) smooth bicubic interpolation.
   - Laser Rangefinder (LRF): Class 1 eye-safe 905 nm pulsed diode laser measuring distances from 3 meters to 2,400 meters with \(\pm 0.5\text{ m}\) accuracy.

2. **Cooled Long-Wave Infrared (LWIR) Cryogenic Sensor:**
   - Sensor Model: AP-CryoSense 640.
   - Detector: Indium Antimonide (InSb) focal plane array operating across the 7.5 \(\mu\text{m}\) to 13.5 \(\mu\text{m}\) spectral band.
   - Resolution: 640 \(\times\) 512 pixels at 60 Hz frame rate.
   - Noise Equivalent Temperature Difference (NETD): \(\le 18\text{ mK}\) at +30°C.
   - Cryogenic Cooling Mechanism: Miniature Stirling closed-cycle cooler (Model AP-Stirling-02) requiring 18 Watts input power to cool the InSb sensor down to its operating temperature of **77 Kelvin (-196.15°C)** within 4.5 minutes of power application.
   - Cryocooler Service Life: 8,000 continuous hours before piston helium recharging is mandated.

---

## 3. Gimbal Stabilization Dynamics & PID Tuning Coefficients

The AP-Gimbal-TX3 achieves sub-milliradian angular pointing precision (\(< 0.008^\circ\) jitter) using direct-drive brushless torquer motors equipped with 21-bit absolute optical magnetic encoders (2,097,152 counts per revolution).

### 3.1 Closed-Loop PID Control Law
The angular rate loop of the optical turret executes a modified proportional-integral-derivative (PID) filter with feedforward acceleration compensation running at 2,000 Hz:

\[
\tau(t) = K_p \cdot e(t) + K_i \int_0^t e(\tau) d\tau + K_d \frac{de(t)}{dt} + J_{ff} \cdot \alpha_{target}(t)
\]

### 3.2 Standard Factory PID Tuning Coefficients
For the Tier-2 AP-1200 chassis with standard payload ballast, the certified PID coefficient parameters are:

| Axis | Proportional Gain (\(K_p\)) | Integral Gain (\(K_i\)) | Derivative Gain (\(K_d\)) | Feedforward (\(J_{ff}\)) | Max Slew Rate |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Yaw (Pan)** | **4.20** | **0.18** | **1.05** | 0.85 | 120° / sec |
| **Pitch (Tilt)** | **3.85** | **0.14** | **0.92** | 0.78 | 90° / sec |
| **Roll (Horizon)**| **5.10** | **0.22** | **1.35** | 0.94 | 140° / sec |

Field recalibration must never exceed a \(\pm 15\%\) deviation from these factory certified coefficients. Setting \(K_p > 5.50\) on the Yaw axis induces mechanical high-frequency oscillatory resonance that can damage the internal optical prism bearings.

---

## 4. Calibration & Drift Compensation Protocols

### 4.1 Compass and IMU Zero-Point Gyro Calibration
Before any mission involving target geo-tracking, the gimbal executes the **AP-Calib-Horizon** sequence:
1. The drone hovers in place for 12 seconds in stable wind conditions (\(< 4.0\text{ m/s}\)).
2. The gimbal locks its optical axis onto the apparent visual horizon using semantic edge detection.
3. The internal Micro-Electro-Mechanical Systems (MEMS) gyroscopes integrate drift over a 10-second sample window; any calculated bias rate exceeding \(0.04^\circ\text{/sec}\) is automatically subtracted into the zero-offset register `REG_GIMBAL_BIAS_COMP`.
4. If calculated drift cannot be nullified within 3 iterations, error code `ERR_GIMBAL_IMU_DRIFT_EXCESSIVE` is flagged and thermal IR tracking is downgraded to manual slew control.

