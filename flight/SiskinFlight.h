// Flight model of the Siskin 5 drone: battery, motors, propellers, air, and the flight controller.
// Plain C++17, no Unreal types. One header, tested by test_flight.cpp.
//
// Units: m, kg, s, rad, N, V, A.  World and body axes: X forward, Y LEFT, Z up (right-handed).
// Unreal is left-handed with Y right, in cm:  position (100x, -100y, 100z),  quaternion FQuat(-x, y, -z, w).  Not tested in Unreal yet.
// The physics runs in equal steps of 1/1200 s. A frame only delivers stick positions, so the frame rate does not change the flight.
// Ground contact and crashes are not here. The game must handle them.
#pragma once
#include "SiskinParams.h"
#include <cmath>

namespace siskin {

struct Vec { double x = 0, y = 0, z = 0; };
inline Vec operator+(const Vec& a, const Vec& b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
inline Vec operator-(const Vec& a, const Vec& b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
inline Vec operator*(const Vec& a, double s) { return {a.x * s, a.y * s, a.z * s}; }
inline double Dot(const Vec& a, const Vec& b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline Vec Cross(const Vec& a, const Vec& b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
inline double Length(const Vec& a) { return std::sqrt(Dot(a, a)); }
inline double Limit(double v, double low, double high) { return v < low ? low : v > high ? high : v; }

struct Quat { double w = 1, x = 0, y = 0, z = 0; };
inline Vec Rotate(const Quat& q, const Vec& v) {                                  // body to world
    const Vec u{q.x, q.y, q.z}, t = Cross(u, v) * 2;
    return v + t * q.w + Cross(u, t);
}
inline Vec RotateBack(const Quat& q, const Vec& v) { return Rotate({q.w, -q.x, -q.y, -q.z}, v); }  // world to body

struct Sticks { double throttle = 0; double roll = 0, pitch = 0, yaw = 0; };       // 0..1, then -1..1: right, forward, right
enum class Mode { Angle, Acro };

// Values that the 3D model and the motor test do not supply. Each "estimate" is a place to tune by flying.
struct Params {
    double stepsPerSecond = 1200;       // a multiple of 120, so 30, 60 and 120 frames per second get whole steps
    double gravity = 9.80665, airDensity = 1.225;
    double dragCoefficient = 1.1;       // estimate: a blunt body, applied to the shadow areas of the model
    double rotorDrag = 6.4e-5;          // N per (rad/s) per (m/s), estimate: from 0.41 1/s, the mean of four values for a 610 g
                                        // quadcopter with six-inch propellers, arXiv 1712.02402, shared over four rotors at our hover speed
    double propPitch = 0.1184;          // m, 4.66 in. Estimate: thrust falls in a straight line to zero at this advance per turn
    double maxAmps = 60;                // estimate: motor current limit of the speed controller
    double batteryAmpHours = 1.2, fullVolts = 25.2, emptyVolts = 19.8;  // 6 cells; straight line between the two is an estimate
    double batteryOhm = 0.020;          // estimate: 6 cells, wires and plug
    double idle = 0.055;                // Betaflight default: motors never stop while armed
    double centerRate = 70, maxRate = 670;          // deg/s, Betaflight 4.5 defaults ("Actual" rates, expo 0)
    double maxLean = 60, levelGain = 5;             // deg, 1/s, Betaflight 4.5 defaults
    Vec kp{0.018, 0.021, 0.08}, ki{0.10, 0.12, 0.30}, kd{0.0003, 0.00035, 0};  // our own tuning
};

struct Rotor {
    double speed = 0, amps = 0, acceleration = 0;    // rad/s, A in the coil, rad/s2
    void Step(double volts, double dt, double maxAmps = 60) {
        const double fitted = data::kOhmZero + data::kOhmSlope * speed;
        const double ohm = fitted > data::kCoilOhm ? fitted : data::kCoilOhm;
        amps = Limit((volts - data::kKe * speed) / ohm, -maxAmps, maxAmps);
        Turn(data::kKe * (amps - data::kIdleAmps), dt);
    }
    void Coast(double dt) { amps = 0; Turn(-data::kKe * data::kIdleAmps, dt); }
private:
    void Turn(double torque, double dt) {
        double next = speed + (torque - data::kTorque * speed * speed) / data::kRotorInertia * dt;
        if (next < 0) next = 0;
        acceleration = (next - speed) / dt;
        speed = next;
    }
};

class Drone {
public:
    explicit Drone(const Params& p = {}) : params(p), volts(p.fullVolts) {}

    Params params;
    Sticks sticks;
    Mode mode = Mode::Angle;
    bool armed = true;                               // false: motors off
    Vec position, velocity;                          // world, center of gravity
    Vec rate;                                        // body, rad/s: +x rolls right, +y puts the nose down, +z turns left
    Quat attitude;
    Rotor rotors[4];                                 // rear right, front right, rear left, front left
    double volts, batteryAmps = 0, usedAmpHours = 0;

    // Call once per frame. A freeze longer than 0.1 s counts as 0.1 s.
    void Advance(double seconds) {
        pending += Limit(seconds, 0, 0.1) * params.stepsPerSecond;
        const int steps = int(pending + 1e-6);
        pending -= steps;
        for (int i = 0; i < steps; ++i) Step(1 / params.stepsPerSecond);
    }

private:
    double pending = 0;
    Vec integral, rateChange;

    static constexpr double kRad = 0.017453292519943295;

    static Vec Inertia(const Vec& w) {
        const auto& I = data::kInertia;
        return {Dot({I[0][0], I[0][1], I[0][2]}, w), Dot({I[1][0], I[1][1], I[1][2]}, w), Dot({I[2][0], I[2][1], I[2][2]}, w)};
    }
    static Vec InertiaInverse(const Vec& t) {        // the inertia matrix is symmetric, so its rows are also its columns
        const auto& I = data::kInertia;
        const Vec a{I[0][0], I[0][1], I[0][2]}, b{I[1][0], I[1][1], I[1][2]}, c{I[2][0], I[2][1], I[2][2]};
        return (Cross(b, c) * t.x + Cross(c, a) * t.y + Cross(a, b) * t.z) * (1 / Dot(a, Cross(b, c)));
    }

    double StickRate(double s) const { return (params.centerRate * s + (params.maxRate - params.centerRate) * s * std::fabs(s)) * kRad; }

    Vec WantedRate() const {
        if (mode == Mode::Acro) return {StickRate(sticks.roll), StickRate(sticks.pitch), -StickRate(sticks.yaw)};
        // Angle mode: turn the "up" direction of the drone toward the direction that the sticks ask for.
        const Vec nose = Rotate(attitude, {1, 0, 0}), up = Rotate(attitude, {0, 0, 1});
        const double heading = std::atan2(nose.y, nose.x), r = sticks.roll * params.maxLean * kRad, p = sticks.pitch * params.maxLean * kRad;
        const double ahead = std::sin(p) * std::cos(r), left = -std::sin(r);
        const Vec want{ahead * std::cos(heading) - left * std::sin(heading), ahead * std::sin(heading) + left * std::cos(heading), std::cos(p) * std::cos(r)};
        Vec axis = Cross(up, want);
        const double size = Length(axis), angle = std::atan2(size, Dot(up, want));
        axis = size > 1e-9 ? axis * (1 / size) : nose;
        const double speed = Limit(params.levelGain * angle, 0, params.maxRate * kRad);
        return RotateBack(attitude, axis * speed + Vec{0, 0, -StickRate(sticks.yaw)});
    }

    // The flight controller: rate error in, share of battery voltage for each motor out.
    void Control(double dt, double duty[4]) {
        const Vec error = WantedRate() - rate, &kp = params.kp, &ki = params.ki, &kd = params.kd;
        const double roll = kp.x * error.x + integral.x - kd.x * rateChange.x;
        const double pitch = kp.y * error.y + integral.y - kd.y * rateChange.y;
        const double yaw = kp.z * error.z + integral.z - kd.z * rateChange.z;
        double low = 0, high = 0;
        for (int i = 0; i < 4; ++i) {
            duty[i] = (data::kPropPos[i][1] > 0 ? roll : -roll) + (data::kPropPos[i][0] < 0 ? pitch : -pitch) - data::kSpin[i] * yaw;
            low = duty[i] < low ? duty[i] : low;
            high = duty[i] > high ? duty[i] : high;
        }
        const double room = 1 - params.idle, scale = high - low > room ? room / (high - low) : 1;
        const double base = Limit(sticks.throttle, params.idle - low * scale, 1 - high * scale);
        for (int i = 0; i < 4; ++i) duty[i] = base + duty[i] * scale;
        const auto collect = [&](double sum, double gain, double e) {   // skip large errors: they come from a fast stick, not from imbalance
            return std::fabs(e) < 1.5 && scale == 1 ? Limit(sum + gain * e * dt, -0.2, 0.2) : sum;
        };
        integral = {collect(integral.x, ki.x, error.x), collect(integral.y, ki.y, error.y), collect(integral.z, ki.z, error.z)};
    }

    void Step(double dt) {
        // Battery and motors
        const double left = Limit(1 - usedAmpHours / params.batteryAmpHours, 0, 1);
        volts = params.emptyVolts + (params.fullVolts - params.emptyVolts) * left - params.batteryOhm * batteryAmps;
        batteryAmps = 0;
        if (armed) {
            double duty[4];
            Control(dt, duty);
            for (int i = 0; i < 4; ++i) {
                rotors[i].Step(duty[i] * volts, dt, params.maxAmps);
                batteryAmps += duty[i] * rotors[i].amps;
            }
        } else {
            integral = {};
            for (Rotor& r : rotors) r.Coast(dt);
        }
        usedAmpHours += batteryAmps * dt / 3600;

        // Forces and torques, body axes
        const Vec air = RotateBack(attitude, velocity);
        const double drag = -0.5 * params.airDensity * params.dragCoefficient * Length(air);
        Vec force{drag * data::kShadowArea[0] * air.x, drag * data::kShadowArea[1] * air.y, drag * data::kShadowArea[2] * air.z}, torque;
        double spin = 0;
        for (int i = 0; i < 4; ++i) {
            const Vec arm{data::kPropPos[i][0], data::kPropPos[i][1], data::kPropPos[i][2]};
            const Vec v = air + Cross(rate, arm);
            const double w = rotors[i].speed, side = -params.rotorDrag * w;
            const Vec f{side * v.x, side * v.y, data::kThrust * w * (w - v.z * 6.283185307179586 / params.propPitch)};
            force = force + f;
            torque = torque + Cross(arm, f);
            torque.z -= data::kSpin[i] * (data::kTorque * w * w + data::kRotorInertia * rotors[i].acceleration);
            spin += data::kSpin[i] * data::kRotorInertia * w;
        }

        // Motion
        const Vec acceleration = Rotate(attitude, force * (1 / data::kMass)) - Vec{0, 0, params.gravity};
        position = position + velocity * dt + acceleration * (dt * dt / 2);
        velocity = velocity + acceleration * dt;

        const auto change = [&](const Vec& w) { return InertiaInverse(torque - Cross(w, Inertia(w) + Vec{0, 0, spin})); };
        const Vec middle = rate + change(rate) * (dt / 2);
        rateChange = change(middle);
        rate = rate + rateChange * dt;

        const double turn = Length(middle) * dt, s = turn > 1e-12 ? std::sin(turn / 2) / turn * dt : dt / 2;
        const Vec u = middle * s, a{attitude.x, attitude.y, attitude.z};
        const double c = std::cos(turn / 2);
        const Vec n = a * c + u * attitude.w + Cross(a, u);
        const double w = attitude.w * c - Dot(a, u), size = std::sqrt(w * w + Dot(n, n));
        attitude = {w / size, n.x / size, n.y / size, n.z / size};
    }
};

}  // namespace siskin
