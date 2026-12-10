#include <tight_inclusion/ccd.hpp>
#include <tight_inclusion/interval_root_finder.hpp>

#include <algorithm>
#include <array>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

using V = ticcd::Vector3;
using S = ticcd::Scalar;
using Motion = std::array<V, 8>;
static_assert(sizeof(S) == sizeof(double), "Tight Inclusion must use double precision here");

struct Box {
    V min;
    V max;
};

Box swept_box(const Motion& motion, int first, int end) {
    Box box{motion[first], motion[first]};
    for (int offset : {0, 4}) {
        for (int i = first; i < end; ++i) {
            box.min = box.min.cwiseMin(motion[offset + i]);
            box.max = box.max.cwiseMax(motion[offset + i]);
        }
    }
    return box;
}

bool candidate(const Box& a, const Box& b, const ticcd::Array3& margin) {
    const S inf = std::numeric_limits<S>::infinity();
    for (int axis = 0; axis < 3; ++axis) {
        if (std::nextafter(a.max[axis] + margin[axis], inf) < b.min[axis] ||
            std::nextafter(b.max[axis] + margin[axis], inf) < a.min[axis]) {
            return false;
        }
    }
    return true;
}

int main() {
    std::cout << std::setprecision(std::numeric_limits<S>::max_digits10);
    std::string id;
    std::string kind;
    S separation, tolerance;
    long limit;
    while (std::cin >> id >> kind >> separation >> tolerance >> limit) {
        const bool vf = kind == "vf";
        if ((!vf && kind != "ee") || !std::isfinite(separation) || separation < 0 ||
            !std::isfinite(tolerance) || tolerance <= 0 || limit < 1) {
            throw std::runtime_error("invalid query parameters for " + id);
        }
        Motion p;
        for (V& vertex : p) {
            if (!(std::cin >> vertex[0] >> vertex[1] >> vertex[2]) || !vertex.allFinite()) {
                throw std::runtime_error("invalid endpoint coordinates for " + id);
            }
        }
        const Box a = swept_box(p, 0, vf ? 1 : 2);
        const Box b = swept_box(p, vf ? 1 : 2, 4);
        const ticcd::Array3 error = ticcd::get_numerical_error(
            std::vector<V>(p.begin(), p.end()), vf, separation > 0);
        const bool aabb = candidate(a, b, ticcd::Array3::Constant(separation));
        S toi = std::numeric_limits<S>::infinity();
        S achieved = tolerance;
        const auto method = ticcd::CCDRootFindingMethod::BREADTH_FIRST_SEARCH;
        // Run all pairs, including rejected AABBs, to audit the candidate filter.
        const bool possible = vf
            ? ticcd::vertexFaceCCD(
                p[0], p[1], p[2], p[3], p[4], p[5], p[6], p[7],
                error, separation, toi, tolerance, 1, limit, achieved, false, method)
            : ticcd::edgeEdgeCCD(
                p[0], p[1], p[2], p[3], p[4], p[5], p[6], p[7],
                error, separation, toi, tolerance, 1, limit, achieved, false, method);
        const auto pad = ticcd::Array3::Constant(separation + std::max(tolerance, achieved)) + error;
        std::cout << id << '\t' << kind << '\t' << aabb << '\t' << candidate(a, b, pad)
                  << '\t' << possible << '\t' << toi << '\t' << achieved
                  << '\t' << error.maxCoeff() << '\n';
    }
    if (!std::cin.eof()) {
        throw std::runtime_error("invalid query record");
    }
}
