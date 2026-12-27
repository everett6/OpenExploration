// RECONSTRUCTED: the original config.hpp was not photographed. The values are the only simple rule that fits the
// static_asserts in project.hpp at all four diameters. No include guard: engine.cpp reads it once per DIAMETER.
namespace additions {
constexpr int diameter = DIAMETER;
constexpr double clearance = DIAMETER / 2.0 + 5.01, chord_cover = clearance + 0.01;
}
