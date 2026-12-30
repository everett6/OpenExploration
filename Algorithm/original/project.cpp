// Continuous catalog contacts for one site and one ten-second Hermite arc.
// Compile as C++17 with IEEE binary64, -ffp-contract=off, no fast math.
// The closed outer and strict inner answers are unions in departure time.
// No step assumes a single pass, monotonicity, or an interior trip age.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <vector>

namespace {
using Tick = int64_t;
constexpr Tick US = 1000000, END = 259200 * US;
constexpr double SLOW = 1.0/RISE, TRIP = 1850.0/RISE;
constexpr double INF = std::numeric_limits<double>::infinity();
static_assert(std::numeric_limits<double>::is_iec559 &&
              std::numeric_limits<double>::digits == 53, "requires binary64");

double down(double x) { return std::nextafter(x, -INF); }
double up(double x) { return std::nextafter(x, INF); }

// Each elementary operation widens its rounded result toward both ends.
struct I {
    double lo, hi;
    I(double x = 0) : lo(x), hi(x) {}
    I(double a, double b) : lo(a), hi(b) {}
};
I rounded(double x) { return {down(x), up(x)}; }
I operator+(I a, I b) { return {down(a.lo + b.lo), up(a.hi + b.hi)}; }
I operator-(I a, I b) { return {down(a.lo - b.hi), up(a.hi - b.lo)}; }
I operator*(I a, I b) {
    double p = a.lo*b.lo, q = a.hi*b.lo, r = a.lo*b.hi, s = a.hi*b.hi;
    return {down(std::min({p,q,r,s})), up(std::max({p,q,r,s}))};
}
I operator*(I a, double f) {
    return f < 0 ? I(down(a.hi*f), up(a.lo*f)) : I(down(a.lo*f), up(a.hi*f));
}
// All divisors here are positive.
I operator/(I a, double f) { return {down(a.lo/f), up(a.hi/f)}; }
I half(I a, I b) { return (a + b) * 0.5; }
I hull(I a, I b) { return {std::min(a.lo,b.lo), std::max(a.hi,b.hi)}; }
double nearest(I a) { return std::max({0., a.lo, -a.hi}); }
double middle(I a) { return (a.lo + a.hi) * 0.5; }

const I pi = rounded(3.141592653589793);
const I low = rounded(6533.135), high = rounded(8383.135);

I clearance_squared(int diameter_km) {
    // R = D/2 + 0.01 km. Both integer operands of the division are
    // exactly representable, so one outward rounding encloses the ratio.
    I radius = rounded((50*diameter_km + 1)/100.);
    return radius*radius;
}

// Reduce by an integer number of quarter-turns, then enclose sine and cosine
// without a libm accuracy assumption. For |x| <= 1 the remainders after
// degrees 20 and 21 are at most 1/21! and 1/22!, both below 1e-19.
struct Rot { I c, s; };
bool rotation(I angle, Rot& result) {
    int k = int(std::round(middle(angle) / (0.5 * pi.lo)));
    I x = angle - pi * (0.5 * k);
    if (x.lo < -1 || x.hi > 1) return false;
    I xx = x*x, c = 1, s = 1, err(-1e-19, 1e-19);
    for (int i = 20; i >= 2; i -= 2) {
        c = I(1) - xx*c / ((i-1)*i);
        s = I(1) - xx*s / ((i+1)*i);
    }
    c = c + err;
    s = x*s + err;
    switch ((k%4 + 4)%4) {
        case 0: result = {c,s}; break;
        case 1: result = {s*(-1),c}; break;
        case 2: result = {c*(-1),s*(-1)}; break;
        case 3: result = {s,c*(-1)}; break;
    }
    return true;
}

struct Point { I r, e, n; };             // radial, east, north in km
using Curve = std::array<Point,8>;

// u in [0,1] parameterizes the original cubic at t0 + 10u. At the start
// azimuth rotate the cubic into horizontal, east, and polar components.
// During the arc multiply the first two by the rotation through 10 omega u.
// For |10 omega| <= 0.001001 the degree-four Taylor remainder in each
// entry is below 2e-17. Add that interval to every Bernstein coefficient:
// their nonnegative basis weights sum to one, so this also encloses a
// remainder that varies with u. Multiplication gives degree 3 + 4 = 7.
Curve arc(const double* p, const double* q, Rot lat, Rot az, I omega) {
    std::array<I,4> a[3];
    for (int j = 0; j != 3; ++j) {
        a[j] = {p[j], I(p[j]) + I(p[j+3])*10/3,
                I(q[j]) - I(q[j+3])*10/3, q[j]};
    }
    I w = omega*10, w2 = w*w, w3 = w2*w, w4 = w2*w2;
    I err(-2e-17,2e-17);
    Rot turn[5];
    for (int j = 0; j <= 4; ++j) {
        // u^k has degree-four controls binom(j,k)/binom(4,k).
        turn[j].c = I(1) - w2*(j*(j-1))/24 + (j == 4 ? w4/24 : I(0)) + err;
        turn[j].s = w*j/4 - w3*(j*(j-1)*(j-2))/144 + err;
    }
    constexpr int b3[] = {1,3,3,1}, b4[] = {1,4,6,4,1};
    constexpr int b7[] = {1,7,21,35,35,21,7,1};
    Curve c{};
    for (int i = 0; i <= 3; ++i) {
        I horizontal = a[0][i]*az.c + a[1][i]*az.s;
        I east = a[1][i]*az.c - a[0][i]*az.s;
        for (int j = 0; j <= 4; ++j) {
            I h = horizontal*turn[j].c + east*turn[j].s;
            I e = east*turn[j].c - horizontal*turn[j].s;
            I weight = I(b3[i]*b4[j])/b7[i+j];
            Point& x = c[i+j];
            x.r = x.r + (h*lat.c + a[2][i]*lat.s)*weight;
            x.e = x.e + e*weight;
            x.n = x.n + (a[2][i]*lat.c - h*lat.s)*weight;
        }
    }
    return c;
}

// Interval de Casteljau. For each possible evaluation point there is an
// enclosed polynomial with that value. The same inclusion holds on either
// half after restricting all of those polynomials by this linear operation.
void split(Curve c, Curve& l, Curve& r) {
    l[0] = c[0];
    r[7] = c[7];
    for (int h = 1; h <= 7; ++h) {
        for (int i = 0; i <= 7-h; ++i) {
            Point& a = c[i];
            const Point& b = c[i+1];
            a = {half(a.r,b.r), half(a.e,b.e), half(a.n,b.n)};
        }
        l[h] = c[0];
        r[7-h] = c[7-h];
    }
}

struct Span { Tick lo, hi; };
using Set = std::vector<Span>;
void add(Set& s, Span x) {
    if (x.lo > x.hi) return;
    auto it = std::lower_bound(s.begin(), s.end(), x.lo,
                               [](Span a, Tick t) { return a.hi < t; });

    auto first = it;
    while (it != s.end() && it->lo <= x.hi) {
        x.lo = std::min(x.lo,it->lo);
        x.hi = std::max(x.hi,it->hi);
        ++it;
    }
    s.insert(s.erase(first,it),x);
}
bool close_enough(const Set& strict, Span possible) {
    for (Span w : strict)
        if (w.lo <= possible.lo + 3 && possible.hi <= w.hi + 3) return true;
    return false;
}

// d0 is the (unclipped) departure for zero radial mismatch at object time t.
// In these local seconds the absolute origin t0 is added only after rounding.
// Distance squared = east^2 + north^2 + (d-d0)^2/4.
I nominal(I t, I r, int dir) {
    return t + (dir ? r-high : low-r)*SLOW;
}

struct Projection {
    Tick origin;
    const I radius2;
    Set outer[2], inner[2];
    int subdivisions = 0;
    Projection(Tick t0, int diameter_km)
        : origin(t0*US), radius2(clearance_squared(diameter_km)) {}

    double strict_halfwidth(I east, I north) const {
        I residual = radius2 - east*east - north*north;
        return residual.lo > 0 ? std::max(0.,down(std::sqrt(residual.lo))) : 0.;
    }

    // Shrink by an extra tick before clipping. A real horizon endpoint
    // remains included if the unrounded strict witness itself covers it.
    void witness(Point x, double t, int mask) {
        double h = strict_halfwidth(x.e,x.n);
        if (!(h > 0)) return;
        for (int d = 0; d < 2; ++d) if (mask & (1<<d)) {
            I c = nominal(t,x.r,d);
            double a = std::max(t-TRIP,up(c.hi-SLOW*h));
            double b = std::min(t,down(c.lo+SLOW*h));
            if (a > b) continue;
            Tick lo = origin + Tick(std::ceil(up(a*US))) + 1;
            Tick hi = origin + Tick(std::floor(down(b*US))) - 1;
            for (Tick end : {Tick(0),END}) {
                double bound = double((end-origin)/US);
                if (a <= bound && bound <= b) {
                    lo = std::min(lo,end);
                    hi = std::max(hi,end);
                }
            }
            add(inner[d],{std::max<Tick>(0,lo),std::min(END,hi)});
        }
    }

    void visit(const Curve& c, double l, double r, int depth, int mask) {
        Point box = c[0];
        for (int i = 1; i <= 7; ++i) {
            box.r = hull(box.r,c[i].r);
            box.e = hull(box.e,c[i].e);
            box.n = hull(box.n,c[i].n);
        }
        I e = nearest(box.e), n = nearest(box.n);
        I residual = radius2 - e*e - n*n;
        if (residual.hi < 0) return;
        double hmax = up(std::sqrt(residual.hi));
        if (box.r.hi < down(low.lo-hmax) || box.r.lo > up(high.hi+hmax)) return;

        Curve left, right;
        split(c,left,right);
        const Point& m = left[7];
        double tm = (l+r)*0.5;
        witness(m,tm,mask);

        // Take a supporting plane of the clearance ball of radius R.
        // For fixed e0,n0 and h>0 with e0^2+n0^2+h^2 <= R^2,
        // Cauchy-Schwarz gives +/- (d-d0) <= 2 (R^2 - e0*east - n0*north) / h.
        // Both resulting bounds are affine in time and the local coordinates,
        // hence their extrema lie within the restricted Bernstein hulls.
        double e0 = middle(m.e), n0 = middle(m.n);
        double h = strict_halfwidth(e0,n0);
        double min_d[2] = {INF,INF}, max_d[2] = {-INF,-INF};
        double min_s[2] = {INF,INF}, max_s[2] = {-INF,-INF};
        for (int i = 0; i <= 7; ++i) {
            I ti = I(l) + I(r-l)*i/7;
            double pad = h > 0 ? up(SLOW*up((radius2 - c[i].e*e0 - c[i].n*n0).hi)/h) : 0;
            for (int d = 0; d < 2; ++d) if (mask & (1<<d)) {
                I center = nominal(ti,c[i].r,d);
                min_d[d] = std::min(min_d[d],center.lo);
                max_d[d] = std::max(max_d[d],center.hi);
                if (h > 0) {
                    min_s[d] = std::min(min_s[d],down(center.lo-pad));
                    max_s[d] = std::max(max_s[d],up(center.hi+pad));
                }
            }
        }

        int next = 0;
        for (int d = 0; d < 2; ++d) if (mask & (1<<d)) {
            double a = std::max(l-TRIP,down(min_d[d]-SLOW*hmax));
            double b = std::min(r,up(max_d[d]+SLOW*hmax));
            if (h > 0) {
                a = std::max(a,min_s[d]);
                b = std::min(b,max_s[d]);
            }
            if (a > b) continue;
            Span x{std::max<Tick>(0, origin + Tick(std::floor(down(a*US)))),
                   std::min(END, origin + Tick(std::ceil(up(b*US))))};
            if (x.lo > x.hi) continue;
            // A limit retains the ENTIRE unresolved outer interval. It never
            // converts a possible contact into a miss or a strict witness.
            if (depth >= 30 || subdivisions >= 4096 || close_enough(inner[d],x))
                add(outer[d],x);
            else
                next |= 1<<d;
        }
        if (next) {
            ++subdivisions;
            visit(left,l,tm,depth+1,next);
            visit(right,tm,r,depth+1,next);
        }
    }
};
} // namespace

// Return -1 on invalid input, -2 on insufficient output rows (retry with
// larger capacity), -3 on arithmetic domain or allocation failure.
extern "C" int project(int64_t t0, const double* p, const double* q,
                       double lat, double lon, double gmst, double omega,
                       int64_t* out, int capacity, int diameter_km) {
    if (diameter_km != 5 && diameter_km != 10 &&
        diameter_km != 20 && diameter_km != 50) return -1;
    if (!p || !q || capacity < 0 || (!out && capacity) ||
        t0 < 0 || t0 > 262890 || !(std::abs(lat) <= 90) ||
        !(std::abs(lon) <= 360) || !(std::abs(gmst) <= 8) ||
        !(std::abs(omega) <= 1e-4)) return -1;
    for (int i = 0; i < 6; ++i)
        if (!(std::abs(p[i]) <= 1e30) || !(std::abs(q[i]) <= 1e30)) return -1;
    try {
        Rot phi, az;
        I w = rounded(omega);
        if (!rotation(rounded(lat)*pi/180,phi) ||
            !rotation(rounded(lon)*pi/180 + rounded(gmst) + w*double(t0),az))
            return -3;
        Curve c = arc(p,q,phi,az,w);
        Projection s(t0,diameter_km);
        s.witness(c[0],0,3);
        s.witness(c[7],10,3);
        s.visit(c,0,10,0,3);
        int count = 0;
        for (int d = 0; d < 2; ++d)
            for (int side = 0; side < 2; ++side)
                count += int((side ? s.inner[d] : s.outer[d]).size());
        if (count > capacity) return -2;
        for (int d = 0; d < 2; ++d)
            for (int side = 0; side < 2; ++side)
                for (Span x : (side ? s.inner[d] : s.outer[d])) {
                    *out++ = d;
                    *out++ = side;
                    *out++ = x.lo;
                    *out++ = x.hi;
                }
        return count;
    } catch (...) {
        return -3;
    }
}
