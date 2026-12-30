// Number tests for SiskinFlight.h. Build and run: test.bat
#include "SiskinFlight.h"
#include <algorithm>
#include <cstdio>
using namespace siskin;

static int failures = 0;
static void Near(const char* what, double got, double want, double tolerance) {
    const bool ok = std::fabs(got - want) <= tolerance;   // NaN fails
    std::printf("  %s %-58s %11.5g  want %.5g +- %.3g\n", ok ? "ok  " : "FAIL", what, got, want, tolerance);
    failures += !ok;
}
static void Between(const char* what, double got, double low, double high) { Near(what, got, (low + high) / 2, (high - low) / 2); }

constexpr double kG = 9.80665, kDeg = 57.29577951308232, kFrame = 1.0 / 60;
static void Fly(Drone& d, double seconds) { for (int i = 0, n = int(std::lround(seconds / kFrame)); i < n; ++i) d.Advance(kFrame); }
static double Lean(const Drone& d) { return std::acos(std::clamp(Rotate(d.attitude, {0, 0, 1}).z, -1.0, 1.0)) * kDeg; }
static double Norm(const Quat& q) { return std::sqrt(q.w * q.w + q.x * q.x + q.y * q.y + q.z * q.z); }

// A test pilot: moves only the throttle stick, to hold zero climb speed.
static void HoldHeight(Drone& d, double seconds) {
    double trim = d.sticks.throttle;
    for (int i = 0, n = int(seconds * 60); i < n; ++i) {
        trim -= 0.002 * d.velocity.z;
        d.sticks.throttle = std::clamp(trim - 0.05 * d.velocity.z, 0.0, 1.0);
        d.Advance(kFrame);
    }
}
static Drone Hovering(Mode mode) {
    Drone d; d.sticks.throttle = 0.22; HoldHeight(d, 6); d.mode = mode; d.position = {}; return d;
}

static void MotorMatchesPublishedTest() {
    std::puts("Motor and propeller against all 11 rows of the published stand test");
    const double rows[11][5] = {{.50,23.62,7.70,17987,585},{.55,23.58,9.36,19348,679},{.60,23.53,11.46,20692,794},{.65,23.49,13.45,22133,890},
        {.70,23.42,16.07,23093,1015},{.75,23.37,18.57,24452,1113},{.80,23.31,21.08,25417,1209},{.85,23.25,23.61,26294,1289},
        {.90,23.19,26.44,27323,1385},{.95,23.10,29.88,28201,1499},{1.0,22.98,34.65,29797,1614}};
    double worstSpeed = 0, worstThrust = 0; Rotor r;
    for (auto& row : rows) {
        r = Rotor{};
        for (int i = 0; i < 2400; ++i) r.Step(row[0] * row[1], 1.0 / 1200);
        worstSpeed = std::max(worstSpeed, std::fabs(r.speed * 9.549297 / row[3] - 1));
        worstThrust = std::max(worstThrust, std::fabs(data::kThrust * r.speed * r.speed / (row[4] * kG * 1e-3) - 1));
    }
    Near("largest speed error (fraction)", worstSpeed, 0, 0.02);
    Near("largest thrust error (fraction)", worstThrust, 0, 0.05);
    Near("current at full throttle (A)", r.amps, 34.65, 34.65 * 0.04);   // torque follows speed squared: 2% speed is 4% current
}

static void ModelAxes() {
    std::puts("Axes: design millimeters to flight meters");
    Near("motor 1 is at the rear: X (m)", data::kPropPos[0][0], -0.076, 1e-4);
    Near("motor 1 is on the right: Y (m), left is positive", data::kPropPos[0][1], -0.080, 1e-4);
    Near("roll inertia (kg m2)", data::kInertia[0][0], 0.001815, 1e-6);
    Near("pitch inertia (kg m2)", data::kInertia[1][1], 0.002156, 1e-6);
}

static void Hover() {
    std::puts("Hover");
    Drone d = Hovering(Mode::Angle);
    const double weight = data::kMass * kG, front = data::kPropPos[1][0], rear = -data::kPropPos[0][0];
    const double wantFront = std::sqrt(weight / 2 * rear / (front + rear) / data::kThrust), wantRear = std::sqrt(weight / 2 * front / (front + rear) / data::kThrust);
    Near("front motor speed (rad/s), calculated from mass", d.rotors[1].speed, wantFront, wantFront * 0.002);
    Near("rear motor speed (rad/s), calculated from mass", d.rotors[0].speed, wantRear, wantRear * 0.002);
    const double start = d.position.z, t = d.sticks.throttle;
    Fly(d, 2);
    Near("height change in 2 s, throttle not moved (m)", d.position.z - start, 0, 0.05);
    Near("lean (deg)", Lean(d), 0, 0.05);
    Between("hover throttle (fraction)", t, 0.18, 0.30);
    std::printf("       hover: throttle %.1f%%, front %.0f rpm, rear %.0f rpm, battery %.1f A at %.2f V\n", t * 100,
        d.rotors[1].speed * 9.549297, d.rotors[0].speed * 9.549297, d.batteryAmps, d.volts);
}

static void FreeFall() {
    std::puts("Free fall, motors off");
    Params noAir; noAir.dragCoefficient = 0;
    Drone d(noAir); d.armed = false; Fly(d, 2);
    Near("distance in 2 s without air (m)", d.position.z, -kG * 2 * 2 / 2, 1e-6);
    Near("speed after 2 s without air (m/s)", d.velocity.z, -kG * 2, 1e-6);
    Drone a; a.armed = false; Fly(a, 2);
    const double terminal = std::sqrt(2 * data::kMass * kG / (1.225 * a.params.dragCoefficient * data::kShadowArea[2]));
    Near("speed after 2 s with air (m/s), textbook formula", a.velocity.z, -terminal * std::tanh(kG * 2 / terminal), 0.01);

    Drone s(noAir); s.armed = false; s.rate = {3, 5, 2};
    auto momentum = [&] {
        const Vec w = s.rate; double L[3];
        for (int i = 0; i < 3; ++i) L[i] = data::kInertia[i][0] * w.x + data::kInertia[i][1] * w.y + data::kInertia[i][2] * w.z;
        return Rotate(s.attitude, {L[0], L[1], L[2]});
    };
    const Vec before = momentum(); Fly(s, 5); const Vec after = momentum();
    const double size = std::hypot(before.x, before.y, before.z);
    Near("tumbling for 5 s: change of angular momentum (fraction)", std::hypot(after.x - before.x, after.y - before.y, after.z - before.z) / size, 0, 0.01);
    Between("tumbling for 5 s: the attitude did change (deg)", Lean(s), 1, 180);
}

static void Directions() {
    std::puts("Stick directions");
    { Drone d = Hovering(Mode::Acro); d.sticks.roll = 0.5; Fly(d, 0.2); Between("roll right: right side goes down", Rotate(d.attitude, {0, -1, 0}).z, -1, -0.1); }
    { Drone d = Hovering(Mode::Acro); d.sticks.pitch = 0.5; Fly(d, 0.2); Between("pitch forward: nose goes down", Rotate(d.attitude, {1, 0, 0}).z, -1, -0.1); }
    { Drone d = Hovering(Mode::Acro); d.sticks.yaw = 0.5; Fly(d, 0.2); Between("yaw right: nose goes right (-Y)", Rotate(d.attitude, {1, 0, 0}).y, -1, -0.1);
      Between("yaw right: counterclockwise motors run faster (rad/s)", d.rotors[1].speed + d.rotors[2].speed - d.rotors[0].speed - d.rotors[3].speed, 1, 4000); }
    { Drone d = Hovering(Mode::Angle); d.sticks.pitch = 0.3; Fly(d, 1); Between("lean forward: flies forward (m/s)", d.velocity.x, 1, 10); Near("lean forward: no side speed (m/s)", d.velocity.y, 0, 0.05); }
    { Drone d = Hovering(Mode::Angle); d.sticks.roll = 0.3; Fly(d, 1); Between("lean right: flies right (m/s)", d.velocity.y, -10, -1); }
}

static void Acro() {
    std::puts("Acro mode (Betaflight default rates: 70 deg/s center, 670 deg/s maximum)");
    double Vec::*axes[3] = {&Vec::x, &Vec::y, &Vec::z}; double Sticks::*stick[3] = {&Sticks::roll, &Sticks::pitch, &Sticks::yaw};
    const char* full[3] = {"full roll (deg/s)", "full pitch (deg/s)", "full yaw (deg/s)"};
    for (int a = 0; a < 3; ++a) {
        Drone d = Hovering(Mode::Acro); d.sticks.throttle = 0.5; d.sticks.*stick[a] = 1;
        const double sign = a == 2 ? -1 : 1; double peak = 0, rise = -1;
        for (int i = 0; i < 1200; ++i) {
            d.Advance(1.0 / 1200); const double r = sign * d.rate.*axes[a] * kDeg; peak = std::max(peak, r);
            if (rise < 0 && r > 0.63 * 670) rise = (i + 1) / 1200.0;
        }
        Near(full[a], sign * d.rate.*axes[a] * kDeg, 670, 15);
        Between("  time to 63% of it (s)", rise, 0.005, a == 2 ? 0.25 : 0.08);
        Between("  highest value (deg/s)", peak, 655, 670 * 1.15);
    }
    Drone d = Hovering(Mode::Acro); d.sticks.roll = 0.5; Fly(d, 0.5);
    Near("half stick (deg/s): 70 x 0.5 + 600 x 0.25", d.rate.x * kDeg, 185, 4);
    d = Hovering(Mode::Acro); d.sticks.roll = 0.5; Fly(d, 0.25); d.sticks.roll = 0; Fly(d, 0.3); const double held = Lean(d); Fly(d, 1);
    Between("stick released: still leaning (deg)", held, 25, 70);
    Near("stick released: lean 1 s later (deg)", Lean(d), held, 2);
    d.sticks.roll = d.sticks.pitch = 1; Fly(d, 20);
    Near("size of the attitude quaternion after 20 s of flips", Norm(d.attitude), 1, 1e-9);
    d = Hovering(Mode::Acro); d.sticks.throttle = 0; d.sticks.roll = 1; Fly(d, 0.5);
    Near("zero throttle: still rolls (deg/s)", d.rate.x * kDeg, 670, 40);
}

static void Angle() {
    std::puts("Angle mode (Betaflight default limit: 60 deg)");
    Drone d = Hovering(Mode::Angle); d.sticks.throttle = 0.4; d.sticks.pitch = 1; Fly(d, 1.5);
    Near("full stick: lean (deg)", Lean(d), 60, 1);
    d.sticks.pitch = 0.5; Fly(d, 1.5); Near("half stick: lean (deg)", Lean(d), 30, 1);
    d.sticks.pitch = 0; double under = 0;
    for (int i = 0; i < 120; ++i) { d.Advance(kFrame); under = std::max(under, -Rotate(d.attitude, {0, 0, 1}).x * kDeg); }
    Near("released: lean after 2 s (deg)", Lean(d), 0, 1);
    Near("released: swings past level by (deg)", under, 0, 5);
    d.sticks.pitch = d.sticks.roll = 1; Fly(d, 2); Between("both sticks full: lean (deg)", Lean(d), 59, 76);
    d = Hovering(Mode::Angle); d.sticks.pitch = 0.5; d.sticks.yaw = 0.5; Fly(d, 3); Near("turning while leaning: lean (deg)", Lean(d), 30, 3);
    d = Hovering(Mode::Angle); d.attitude = {0, 1, 0, 0}; d.sticks.throttle = 0.3; Fly(d, 2); Near("started upside down: lean after 2 s (deg)", Lean(d), 0, 1);
}

// The same stick movements, changed only at multiples of 1/30 s.
static Drone Course(int framesPerSecond, double stepsPerSecond) {
    Params p; p.stepsPerSecond = stepsPerSecond; Drone d(p);
    for (int i = 0; i < 10 * framesPerSecond; ++i) {
        const int beat = i * 30 / framesPerSecond;
        d.mode = beat < 150 ? Mode::Angle : Mode::Acro;
        d.sticks = {0.28 + 0.12 * std::sin(beat * 0.1), 0.6 * std::sin(beat * 0.07), 0.5 * std::sin(beat * 0.05), 0.4 * std::sin(beat * 0.03)};
        d.Advance(1.0 / framesPerSecond);
    }
    return d;
}
static double Apart(const Drone& a, const Drone& b) { return std::hypot(a.position.x - b.position.x, a.position.y - b.position.y, a.position.z - b.position.z); }

static void FrameRate() {
    std::puts("Same 10 s flight at different frame rates");
    const Drone a = Course(30, 1200), b = Course(60, 1200), c = Course(120, 1200), fine = Course(60, 4800);
    std::printf("       end point %.3f, %.3f, %.3f m\n", a.position.x, a.position.y, a.position.z);
    Between("the course goes somewhere (m)", std::hypot(a.position.x, a.position.y, a.position.z), 5, 1000);
    Near("30 against 60 frames per second (m)", Apart(a, b), 0, 0);
    Near("30 against 120 frames per second (m)", Apart(a, c), 0, 0);
    Near("motor 1 speed, 30 against 120 (rad/s)", a.rotors[0].speed, c.rotors[0].speed, 0);
    Near("1200 against 4800 steps per second (m)", Apart(b, fine), 0, 0.25);
    Drone even = Hovering(Mode::Angle), odd = even; even.sticks.pitch = odd.sticks.pitch = 0.4;
    for (int i = 0; i < 288; ++i) even.Advance(1.0 / 144);
    for (int i = 0; i < 100; ++i) { odd.Advance(0.0131); odd.Advance(0.0069); }
    Near("uneven frames, 2 s: distance apart (m)", Apart(even, odd), 0, 0.02);
    Drone hitch; hitch.armed = false; hitch.Advance(5);
    Between("a 5 s freeze counts as 0.1 s: fall (m)", -hitch.position.z, 0.045, 0.0491);
}

static void Limits() {
    std::puts("Full throttle and speed (wide limits: drag and battery are estimates)");
    Drone d = Hovering(Mode::Angle); const double rest = d.volts; d.sticks.throttle = 1; double push = 0, lowest = rest;
    for (int i = 0; i < 30; ++i) { const double v = d.velocity.z; d.Advance(kFrame); push = std::max(push, (d.velocity.z - v) / kFrame / kG + 1); lowest = std::min(lowest, d.volts); }
    Between("largest push / weight", push, 7, 10.2);
    Between("battery voltage drop after 0.5 s (V)", rest - d.volts, 0.5, 4);
    std::printf("       lowest voltage while the motors speed up: %.1f V, battery after 0.5 s: %.0f A\n", lowest, d.batteryAmps);
    Fly(d, 3); Between("climb speed (m/s)", d.velocity.z, 25, 55);
    Near("full throttle: the drone does not shake (deg/s)", Length(d.rate) * kDeg, 0, 0.5);
    Drone f = Hovering(Mode::Acro); f.sticks.pitch = 0.5; for (int i = 0; i < 120 && Lean(f) < 80; ++i) f.Advance(kFrame);
    f.sticks.pitch = 0; f.sticks.throttle = 1; Fly(f, 5);
    Between("top speed leaning about 80 deg (km/h)", std::hypot(f.velocity.x, f.velocity.y) * 3.6, 100, 200);
    Drone e = Hovering(Mode::Angle); e.usedAmpHours = 1.2; Fly(e, 0.1); Between("empty battery (V)", e.volts, 17, 20);
}

int main() {
    ModelAxes(); MotorMatchesPublishedTest(); Hover(); FreeFall(); Directions(); Acro(); Angle(); FrameRate(); Limits();
    std::printf("\n%s: %d failed\n", failures ? "FAIL" : "PASS", failures);
    return failures != 0;
}
