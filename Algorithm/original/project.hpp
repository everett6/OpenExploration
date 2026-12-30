
#include "config.hpp"
#include "unit.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <initializer_list>
#include <limits>
#include <stdexcept>

namespace additions {
namespace projection_detail {

constexpr double rise = RISE, slow = 1.0/RISE, duration = 1850.0/RISE, last_start = 259200.0;
// Keep the original pilot constants at D=5. All four cases admit a
// 30-second band. See Projection.md for the bounds at the widest clearance.
constexpr double max_width = 30.000001;
constexpr double midpoint_limit = diameter == 5 ? 140.0 : 160.0;
constexpr double guard = diameter == 5 ? 1e-6 : 1e-5;  // km^2
constexpr int edge_steps = diameter == 5 ? 37 : 38;
static_assert(midpoint_limit > chord_cover + 8.5 * max_width / 2 + 1.0);
static_assert(midpoint_limit + 8.5 * max_width / 2 < 288.0);
static_assert(chord_cover + max_width / 2 < 46.0);
static_assert(max_width + 4 * chord_cover < (1LL << edge_steps) * 1e-9);
constexpr std::int64_t last_tick = 259200000000LL;
static_assert(std::numeric_limits<double>::is_iec559 &&
              std::numeric_limits<double>::digits == 53, "Requires binary64");

struct Jet { double value, first, second; };
struct Minimum { double t, value; };

// Both objectives have second derivative above 70 throughout the band.
// Only the residual or a one-sided endpoint test can accept a minimizer.
template<class Evaluate>
inline Minimum minimum(double a, double b, const Evaluate& evaluate) {
    constexpr double tol = 1e-4;
    double t = a + (b - a) * 0.5;
    for (int k = 0; k < 6; ++k) {
        const auto j = evaluate(t);
        if ((t == a || j.first <= tol) && (t == b || j.first >= -tol))
            return {t, j.value};
        t = std::clamp(t - j.first / j.second, a, b);
    }
    const auto left = evaluate(a), right = evaluate(b);
    if (left.first >= -tol) return {a, left.value};
    if (right.first <= tol) return {b, right.value};
    for (int k = 0; k < 45; ++k) {
        t = a + (b - a) * 0.5;
        const auto j = evaluate(t);
        if (std::abs(j.first) <= tol) return {t, j.value};
        if (j.first < 0) a = t;
        else b = t;
    }
    throw std::runtime_error("Unresolved passage minimizer");
}

// Move one binary64 step past any rounding in the multiplication.
inline std::int64_t tick(double t, bool up) {
    constexpr double inf = std::numeric_limits<double>::infinity();
    const double scaled = std::nextafter(t * 1e6, up ? inf : -inf);
    return static_cast<std::int64_t>(up ? std::ceil(scaled) : std::floor(scaled));
}  // [brace added: lines 64-65 are not in the photos]

}  // namespace projection_detail

// One absolute time band for one site and one circular position.
// emit(inbound, inner, start_us, stop_us) receives closed entry intervals.
template<class Emit>
void project(double radius, double inc, double node, double phase, double n,
             double lat, double az, double omega, double lo, double hi, Emit emit) {
    namespace p = projection_detail;
    if (!(6538.0 <= radius && radius <= 8379.0 &&
          6.88 <= radius * n && radius * n <= 7.82 && std::abs(radius * omega) <= 0.62 &&
          std::abs(inc) <= 10 && std::abs(node) <= 10 && std::abs(phase) <= 10 &&
          std::abs(lat) <= 10 && std::abs(az) <= 10 &&
          0 <= lo && lo <= hi && hi <= p::last_start + p::duration && hi - lo <= p::max_width))
        throw std::invalid_argument("Passage outside projection bounds");

    // Rotate both positions by -node. Form the Cartesian difference before
    // squaring to retain precision at short ranges and at exact coincidence.
    const double ci = cosine(inc), si = sine(inc);
    const double cl = cosine(lat), sl = sine(lat), a0 = az - node;
    const auto chord = [=](double t) -> p::Jet {
        const double u = std::fma(n, t, phase), a = std::fma(omega, t, a0);
        const double cu = cosine(u), su = sine(u);
        const double sx = cl * cosine(a), sy = cl * sine(a);
        const double x = radius * (cu - sx), y = radius * (ci * su - sy);
        const double z = radius * (si * su - sl);
        const double vx = radius * (-n * su + omega * sy);
        const double vy = radius * (n * ci * cu - omega * sx), vz = radius * n * si * cu;
        const double ax = radius * (-n * n * cu + omega * omega * sx);
        const double ay = radius * (-n * n * ci * su + omega * omega * sy);
        const double azz = -radius * n * n * si * su;
        return {x*x + y*y + z*z, 2*(x*vx + y*vy + z*vz),
                2*(vx*vx + vy*vy + vz*vz + x*ax + y*ay + z*azz)};
    };
    if (chord(lo + (hi - lo) * 0.5).value > p::midpoint_limit * p::midpoint_limit) return;
    const auto best = p::minimum(lo, hi, chord);
    if (best.value > chord_cover * chord_cover) return;

    for (bool inbound : {false, true}) {
        const double sign = inbound ? -1.0 : 1.0;
        const double age0 = p::slow * (inbound ? 8383.135 - radius : radius - 6533.135);
        const double first = std::max(0.0, lo - age0 - p::slow * chord_cover);
        const double last = std::min(p::last_start, hi - age0 + p::slow * chord_cover);
        if (first > last) continue;
        // At a given t the unconstrained optimum radial offset is -C/(2r).
        const double center = std::clamp(best.t - age0 + sign * best.value / (2 * p::rise * radius),
                                         first, last);
        for (bool inner : {false, true}) {
            const double threshold = clearance * clearance +
                                     (inner ? -p::guard : p::guard);
            const auto accepts = [&](double d) {
                double end = d + p::duration;
                if (d != 0 && d != p::last_start)
                    end = std::nextafter(end, inner ? 0.0 : end + 1.0);
                const double a = std::max(lo, d), b = std::min(hi, end);
                if (a > b) return false;
                return p::minimum(a, b, [&](double t) -> p::Jet {
                    const auto c = chord(t);
                    const double dr = sign * p::rise * ((t - d) - age0);
                    const double scale = 1 + dr / radius;
                    return {dr * dr + scale * c.value,
                            scale * c.first + sign * p::rise * (2 * dr + c.value / radius),
                            scale * c.second + 2 * sign * p::rise * c.first / radius + 2 * p::rise * p::rise};
                }).value <= threshold;
            };
            if (!accepts(center)) continue;
            const auto edge = [&](double far) {
                double near = center;
                if (far == near || accepts(far)) return far;
                for (int k = 0; k < p::edge_steps; ++k) {
                    const double mid = near + (far - near) * 0.5;
                    if (accepts(mid)) near = mid;
                    else far = mid;
                }
                return inner ? near : far;
            };
            const double left = edge(first), right = edge(last);
            std::int64_t start = p::tick(left, inner) + (inner ? 1 : 0);
            std::int64_t stop = p::tick(right, !inner) - (inner ? 1 : 0);
            if (!inner) {
                start = std::max<std::int64_t>(start, 0);
                stop = std::min(stop, p::last_tick);
            } else {
                // These horizon points passed the strict test at their exact
                // times. Keep the witness even for a singleton intersection.
                if (left == 0) { start = 0; stop = std::max<std::int64_t>(0, stop); }
                if (right == p::last_start) {
                    stop = p::last_tick;
                    start = std::min(start, p::last_tick);
                }
            }
            if (start <= stop) emit(inbound, inner, start, stop);
        }
    }
}

}  // namespace additions
