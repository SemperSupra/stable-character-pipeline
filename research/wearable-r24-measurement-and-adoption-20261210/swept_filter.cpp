#include <algorithm>
#include <array>
#include <cfenv>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <numeric>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

using V = std::array<double, 3>;
using Pair = std::pair<int, int>;
using Pairs = std::vector<Pair>;
using Clock = std::chrono::steady_clock;
constexpr double inf = std::numeric_limits<double>::infinity();
constexpr int leaf_size = 4;
constexpr std::array<const char*, 3> group_names{"sleeve_v-body_f", "body_v-sleeve_f", "ee"};

struct Box { V low, high; };
struct PrimitiveIndex {
    int vertices;
    std::vector<std::array<int, 3>> faces;
    std::vector<std::array<int, 2>> edges;
};
struct Motion { V first, last; };
struct Interval { int begin, end; std::array<std::vector<Motion>, 2> meshes; };
struct Fixture {
    std::vector<double> margins;
    std::array<PrimitiveIndex, 2> topology;
    std::vector<Interval> intervals;
};
struct BoundSets { std::vector<Box> vertices, faces, edges; };
struct Group { const std::vector<Box>& left; const std::vector<Box>& right; };
struct Counters { std::int64_t nodes = 0, leaves = 0; };
struct Stages {
    std::int64_t sweep = 0, build = 0, refit = 0, pad = 0, filter = 0, order = 0;
};

void require(bool valid, const char* message) {
    if (!valid) { throw std::runtime_error(message); }
}

std::int64_t elapsed(Clock::time_point start) {
    return std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start).count();
}

Box united(const Box& a, const Box& b) {
    Box result;
    for (int axis = 0; axis < 3; ++axis) {
        result.low[axis] = std::min(a.low[axis], b.low[axis]);
        result.high[axis] = std::max(a.high[axis], b.high[axis]);
    }
    return result;
}

Box padded(Box b, double margin) {
    for (double& upper : b.high) { upper = std::nextafter(upper + margin, inf); }
    return b;
}

bool overlaps(const Box& a, const Box& b) {
    for (int axis = 0; axis < 3; ++axis) {
        if (a.high[axis] < b.low[axis] || b.high[axis] < a.low[axis]) { return false; }
    }
    return true;
}

template <std::size_t Arity>
std::vector<Box> primitive_bounds(const std::vector<Box>& vertices,
                                  const std::vector<std::array<int, Arity>>& indices) {
    std::vector<Box> result;
    result.reserve(indices.size());
    for (const auto& index : indices) {
        Box bounds = vertices[index[0]];
        for (std::size_t i = 1; i < Arity; ++i) { bounds = united(bounds, vertices[index[i]]); }
        result.push_back(bounds);
    }
    return result;
}

BoundSets swept_bounds(const std::vector<Motion>& motion, const PrimitiveIndex& topology) {
    std::vector<Box> vertices;
    vertices.reserve(motion.size());
    for (const Motion& vertex : motion) {
        vertices.push_back(united({vertex.first, vertex.first}, {vertex.last, vertex.last}));
    }
    auto faces = primitive_bounds(vertices, topology.faces);
    auto edges = primitive_bounds(vertices, topology.edges);
    return {std::move(vertices), std::move(faces), std::move(edges)};
}

std::array<Group, 3> groups(const BoundSets& body, const BoundSets& sleeve) {
    return {{{sleeve.vertices, body.faces}, {body.vertices, sleeve.faces}, {sleeve.edges, body.edges}}};
}

std::vector<Box> pad_boxes(const std::vector<Box>& raw, double margin) {
    std::vector<Box> result;
    result.reserve(raw.size());
    for (const auto& b : raw) { result.push_back(padded(b, margin)); }
    return result;
}

Pairs cartesian(const std::vector<Box>& left, const std::vector<Box>& right) {
    Pairs result;
    for (int i = 0; i < static_cast<int>(left.size()); ++i) {
        for (int j = 0; j < static_cast<int>(right.size()); ++j) {
            if (overlaps(left[i], right[j])) { result.emplace_back(i, j); }
        }
    }
    return result;
}

struct Tree {
    struct Node { Box box; int begin, end, left = -1, right = -1; };
    std::vector<int> order;
    std::vector<Node> nodes;

    int build_range(const std::vector<Box>& boxes, int begin, int end) {
        Box box = boxes[order[begin]];
        for (int i = begin + 1; i < end; ++i) { box = united(box, boxes[order[i]]); }
        const int node = nodes.size();
        nodes.push_back({box, begin, end});
        if (end - begin <= leaf_size) { return node; }
        int axis = 0;
        for (int candidate = 1; candidate < 3; ++candidate) {
            if (box.high[candidate] - box.low[candidate] > box.high[axis] - box.low[axis]) {
                axis = candidate;
            }
        }
        const int midpoint = begin + (end - begin) / 2;
        const auto key = [&](int id) {
            return std::pair{boxes[id].low[axis] + boxes[id].high[axis], id};
        };
        std::nth_element(order.begin() + begin, order.begin() + midpoint, order.begin() + end,
                         [&](int a, int b) { return key(a) < key(b); });
        nodes[node].left = build_range(boxes, begin, midpoint);
        nodes[node].right = build_range(boxes, midpoint, end);
        return node;
    }

    void build(const std::vector<Box>& boxes) {
        require(!boxes.empty(), "empty hierarchy input");
        order.resize(boxes.size());
        std::iota(order.begin(), order.end(), 0);
        nodes.clear();
        // Full-build timing includes new storage, even after processing an earlier interval.
        nodes.reserve(2 * boxes.size());
        build_range(boxes, 0, order.size());
    }

    void refit(const std::vector<Box>& boxes) {
        require(order.size() == boxes.size() && !nodes.empty(), "invalid refit topology");
        for (auto node = nodes.rbegin(); node != nodes.rend(); ++node) {
            if (node->left >= 0) {
                node->box = united(nodes[node->left].box, nodes[node->right].box);
            } else {
                node->box = boxes[order[node->begin]];
                for (int item = node->begin + 1; item < node->end; ++item) {
                    node->box = united(node->box, boxes[order[item]]);
                }
            }
        }
    }

    std::vector<Box> padded_nodes(double margin) const {
        std::vector<Box> result;
        result.reserve(nodes.size());
        for (const auto& node : nodes) { result.push_back(padded(node.box, margin)); }
        return result;
    }

    template <bool count>
    void visit(int node_id, int left_id, const Box& left, const std::vector<Box>& right,
               const std::vector<Box>& bounds, Pairs& result, Counters& counters) const {
        if constexpr (count) { ++counters.nodes; }
        if (!overlaps(left, bounds[node_id])) { return; }
        const Node& node = nodes[node_id];
        if (node.left >= 0) {
            visit<count>(node.left, left_id, left, right, bounds, result, counters);
            visit<count>(node.right, left_id, left, right, bounds, result, counters);
            return;
        }
        for (int entry = node.begin; entry < node.end; ++entry) {
            if constexpr (count) { ++counters.leaves; }
            const int right_id = order[entry];
            if (overlaps(left, right[right_id])) { result.emplace_back(left_id, right_id); }
        }
    }

    template <bool count>
    Pairs query(const std::vector<Box>& left, const std::vector<Box>& right,
                const std::vector<Box>& bounds, Counters& counters) const {
        Pairs result;
        for (int i = 0; i < static_cast<int>(left.size()); ++i) {
            visit<count>(0, i, left[i], right, bounds, result, counters);
        }
        return result;
    }
};

enum class Strategy { cartesian, bvh_build, bvh_refit };

const char* name(Strategy strategy) {
    switch (strategy) {
        case Strategy::cartesian: return "cartesian";
        case Strategy::bvh_build: return "bvh_build";
        case Strategy::bvh_refit: return "bvh_refit";
    }
    throw std::runtime_error("unknown strategy");
}

Fixture read_fixture(const char* path) {
    std::ifstream input(path);
    int intervals = 0, margins = 0;
    require(static_cast<bool>(input >> intervals >> margins) && intervals == 4 && margins == 3,
            "fixture interval/margin census");
    Fixture fixture;
    fixture.margins.resize(margins);
    for (double& margin : fixture.margins) {
        require(static_cast<bool>(input >> margin) && std::isfinite(margin) && margin >= 0,
                "invalid margin");
    }
    require(fixture.margins == std::vector<double>{0, 0.002, 0.010}, "published margins");
    for (auto& topology : fixture.topology) {
        int faces = 0, edges = 0;
        require(static_cast<bool>(input >> topology.vertices >> faces >> edges)
                && topology.vertices > 0 && faces > 0 && edges > 0, "invalid primitive counts");
        topology.faces.resize(faces);
        topology.edges.resize(edges);
        const auto read_indices = [&](auto& indices) {
            for (auto& index : indices) {
                for (int& v : index) {
                    require(static_cast<bool>(input >> v) && v >= 0 && v < topology.vertices,
                            "invalid topology index");
                }
            }
        };
        read_indices(topology.faces);
        read_indices(topology.edges);
    }
    fixture.intervals.resize(intervals);
    for (auto& sample : fixture.intervals) {
        require(static_cast<bool>(input >> sample.begin >> sample.end) && sample.end == sample.begin + 1,
                "invalid source quarter-tick interval");
        for (int mesh = 0; mesh < 2; ++mesh) {
            sample.meshes[mesh].resize(fixture.topology[mesh].vertices);
            for (auto& motion : sample.meshes[mesh]) {
                for (auto* position : {&motion.first, &motion.last}) {
                    for (double& coordinate : *position) {
                        require(static_cast<bool>(input >> coordinate) && std::isfinite(coordinate),
                                "nonfinite fixture coordinate");
                    }
                }
            }
        }
    }
    std::string extra;
    require(!(input >> extra) && input.eof(), "trailing fixture data");
    return fixture;
}

Fixture tiled(const Fixture& base, int side) {
    Fixture result;
    result.margins = base.margins;
    result.intervals.resize(base.intervals.size());
    for (std::size_t i = 0; i < base.intervals.size(); ++i) {
        result.intervals[i].begin = base.intervals[i].begin;
        result.intervals[i].end = base.intervals[i].end;
    }
    for (int mesh = 0; mesh < 2; ++mesh) {
        const auto& original = base.topology[mesh];
        auto& extended = result.topology[mesh];
        extended.vertices = original.vertices * side * side;
        for (int tile = 0; tile < side * side; ++tile) {
            for (auto face : original.faces) {
                for (int& v : face) { v += tile * original.vertices; }
                extended.faces.push_back(face);
            }
            for (auto edge : original.edges) {
                for (int& v : edge) { v += tile * original.vertices; }
                extended.edges.push_back(edge);
            }
            const double x = 2.0 * (tile % side);
            const double y = 2.0 * (tile / side);
            for (std::size_t i = 0; i < base.intervals.size(); ++i) {
                for (auto v : base.intervals[i].meshes[mesh]) {
                    for (auto* point : {&v.first, &v.last}) {
                        (*point)[0] += x;
                        (*point)[1] += y;
                    }
                    result.intervals[i].meshes[mesh].push_back(v);
                }
            }
        }
    }
    return result;
}

std::array<BoundSets, 2> bounds(const Fixture& fixture, const Interval& interval) {
    return {swept_bounds(interval.meshes[0], fixture.topology[0]),
            swept_bounds(interval.meshes[1], fixture.topology[1])};
}

void verify(const Fixture& fixture, int tiles, std::ostream& ids, std::ostream& report) {
    std::array<Tree, 3> refits;
    for (std::size_t i = 0; i < fixture.intervals.size(); ++i) {
        const auto& interval = fixture.intervals[i];
        const auto geometry = bounds(fixture, interval);
        const auto paired = groups(geometry[0], geometry[1]);
        for (int group = 0; group < 3; ++group) {
            const auto& [left, right] = paired[group];
            Tree fresh;
            fresh.build(right);
            if (i == 0) { refits[group].build(right); }
            else { refits[group].refit(right); }
            for (std::size_t m = 0; m < fixture.margins.size(); ++m) {
                const double margin = fixture.margins[m];
                const auto a = pad_boxes(left, margin);
                const auto b = pad_boxes(right, margin);
                Counters fresh_count, refit_count;
                const auto complete = cartesian(a, b);
                auto rebuilt = fresh.query<true>(a, b, fresh.padded_nodes(margin), fresh_count);
                auto refit = refits[group].query<true>(a, b, refits[group].padded_nodes(margin), refit_count);
                std::sort(rebuilt.begin(), rebuilt.end());
                std::sort(refit.begin(), refit.end());
                const std::string key = (tiles == 1 ? "native:" : "tiles" + std::to_string(tiles) + ":")
                                      + std::to_string(interval.begin) + "-" + std::to_string(interval.end)
                                      + ":" + std::to_string(m) + ":" + group_names[group];
                if (complete != rebuilt || complete != refit) { throw std::runtime_error("ID mismatch " + key); }
                for (const auto& [u, v] : complete) {
                    if (tiles == 1) { ids << key << ':' << u << ':' << v << '\n'; }
                    else {
                        require(u / (a.size() / tiles) == v / (b.size() / tiles), "inter-tile leakage");
                    }
                }
                report << key << '\t' << tiles << '\t' << a.size() * b.size() << '\t' << complete.size() << '\t'
                       << fresh_count.nodes << '\t' << fresh_count.leaves << '\t' << refit_count.nodes << '\t'
                       << refit_count.leaves << '\n';
            }
        }
    }
}

std::uint64_t profile(const Fixture& fixture, Strategy strategy, Stages& times) {
    std::array<Tree, 3> trees;
    std::uint64_t checksum = 0;
    const bool hierarchy = strategy != Strategy::cartesian;
    for (std::size_t interval = 0; interval < fixture.intervals.size(); ++interval) {
        auto start = Clock::now();
        const auto geometry = bounds(fixture, fixture.intervals[interval]);
        times.sweep += elapsed(start);
        const auto paired = groups(geometry[0], geometry[1]);
        for (int group = 0; group < 3; ++group) {
            const auto& [left, right] = paired[group];
            auto& tree = trees[group];
            if (hierarchy) {
                start = Clock::now();
                if (interval == 0 || strategy == Strategy::bvh_build) {
                    tree = Tree{};
                    tree.build(right);
                    times.build += elapsed(start);
                } else {
                    tree.refit(right);
                    times.refit += elapsed(start);
                }
            }
            for (double margin : fixture.margins) {
                start = Clock::now();
                const auto a = pad_boxes(left, margin);
                const auto b = pad_boxes(right, margin);
                const auto n = hierarchy ? tree.padded_nodes(margin) : std::vector<Box>{};
                times.pad += elapsed(start);
                Counters unused;
                start = Clock::now();
                auto result = hierarchy ? tree.query<false>(a, b, n, unused) : cartesian(a, b);
                times.filter += elapsed(start);
                if (hierarchy) {
                    start = Clock::now();
                    std::sort(result.begin(), result.end());
                    times.order += elapsed(start);
                }
                checksum += result.size();
                if (!result.empty()) { checksum += result.front().first + result.back().second; }
            }
        }
    }
    return checksum;
}

void benchmark(const Fixture& fixture, int tiles, std::ostream& out) {
    const std::array modes{Strategy::cartesian, Strategy::bvh_build, Strategy::bvh_refit};
    const int samples = tiles == 1 ? 41 : 11;
    const int batches = tiles == 1 ? 8 : 1;
    Stages warmup;
    const auto expected = profile(fixture, modes[0], warmup);
    for (const auto mode : modes) {
        require(profile(fixture, mode, warmup) == expected, "warmup candidate checksum");
    }
    for (int sample = 0; sample < samples; ++sample) {
        for (int order = 0; order < 3; ++order) {
            const auto mode = modes[(sample + order) % 3];
            Stages times;
            std::uint64_t checksum = 0;
            const auto start = Clock::now();
            for (int batch = 0; batch < batches; ++batch) { checksum += profile(fixture, mode, times); }
            const auto total = elapsed(start);
            require(checksum == batches * expected, "measured candidate checksum");
            out << tiles << '\t' << name(mode) << '\t' << sample << '\t' << batches << '\t'
                << times.sweep << '\t' << times.build << '\t' << times.refit << '\t' << times.pad << '\t'
                << times.filter << '\t' << times.order << '\t' << total << '\n';
        }
    }
}

Box point(double x, double y = 0, double z = 0) {
    return {{x, y, z}, {x, y, z}};
}

bool without_outward_padding(Box left, Box right, double margin) {
    for (double& value : left.high) { value += margin; }
    for (double& value : right.high) { value += margin; }
    return overlaps(left, right);
}

void run_controls(std::ostream& out) {
    auto compare = [&](const std::string& label, Box a, Box b, double margin, bool expected) {
        const std::vector<Box> left{a};
        const std::vector<Box> right{
            point(-100), point(-90), point(-80), point(-70), b,
            point(70), point(80), point(90), point(100)};
        const auto lo = pad_boxes(left, margin);
        const auto hi = pad_boxes(right, margin);
        Tree tree;
        tree.build(right);
        Counters measured;
        auto found = tree.query<true>(lo, hi, tree.padded_nodes(margin), measured);
        std::sort(found.begin(), found.end());
        const Pairs exact = expected ? Pairs{{0, 4}} : Pairs{};
        require(measured.nodes > 1 && found == exact && cartesian(lo, hi) == exact, label.c_str());
        out << label << '\t' << (expected ? "retained" : "pruned") << '\n';
    };
    const Box origin = point(0);
    compare("touch_zero_margin", united(point(-1, -1, -1), origin), point(0), 0, true);
    for (int i = 0; i < 3; ++i) {
        const double margin = std::array{0.0, 0.002, 0.010}[i];
        const double boundary = std::nextafter(margin, inf);
        const double outside = std::nextafter(boundary, inf);
        const std::string suffix = "_margin_" + std::to_string(i);
        compare("exact_threshold" + suffix, origin, point(margin), margin, true);
        compare("one_ulp_outward" + suffix, origin, point(boundary), margin, true);
        compare("one_ulp_outward_swapped" + suffix, point(boundary), origin, margin, true);
        compare("two_ulps_outside" + suffix, origin, point(outside), margin, false);
        require(!without_outward_padding(origin, point(boundary), margin), "unrounded negative escaped");
        require(padded(origin, margin).high[0] <= point(boundary).low[0], "open comparison negative escaped");
        out << "negative_unrounded_prunes" << suffix << '\n';
        out << "negative_open_comparison_prunes" << suffix << '\n';
    }
    const double outside_yz = std::nextafter(std::nextafter(0.010, inf), inf);
    compare("separation_on_y_only", origin, point(0, outside_yz), 0.010, false);
    compare("separation_on_z_only", origin, point(0, 0, outside_yz), 0.010, false);

    const PrimitiveIndex vertex{1, {}, {}};
    const PrimitiveIndex triangle{3, {{0, 1, 2}}, {}};
    const auto moving = swept_bounds({{{0, 0, 1}, {0, 0, 0}}}, vertex);
    const auto stationary = swept_bounds({{{0, 0, 0}, {0, 0, 0}},
                                           {{1, 0, 0}, {1, 0, 0}},
                                           {{0, 1, 0}, {0, 1, 0}}}, triangle);
    compare("vertex_face_endpoint_tangency", moving.vertices[0], stationary.faces[0], 0, true);
    require(!without_outward_padding(point(0, 0, 1), stationary.faces[0], 0), "start-only negative escaped");
    out << "negative_start_only_prunes_tangency\n";

    std::vector<Box> right{point(100), point(101), point(102), point(103), point(104)};
    Tree moving_tree;
    moving_tree.build(right);
    right[1] = point(0.002);
    const auto left = pad_boxes({origin}, 0.002);
    const auto updated = pad_boxes(right, 0.002);
    Counters measured;
    require(moving_tree.query<true>(left, updated, moving_tree.padded_nodes(0.002), measured).empty(),
            "stale tree negative escaped");
    moving_tree.refit(right);
    const Pairs exact{{0, 1}};
    require(moving_tree.query<true>(left, updated, moving_tree.padded_nodes(0.002), measured) == exact
            && cartesian(left, updated) == exact, "refit missed moved boundary primitive");
    out << "negative_stale_tree_prunes_tangency\n";
    out << "refit_moved_primitive_tangency\tretained\n";
}

int main(int argc, char** argv) {
    static_assert(std::numeric_limits<double>::is_iec559, "IEEE-754 binary64 required");
    require(std::fegetround() == FE_TONEAREST && argc == 3, "usage: swept_filter FIXTURE LABEL");
    const Fixture fixture = read_fixture(argv[1]);
    const std::string label = argv[2];
    std::ofstream ids(label + "-candidate-ids.txt");
    std::ofstream counts(label + "-counts.tsv");
    std::ofstream timing(label + "-timing.tsv");
    std::ofstream controls(label + "-controls.txt");
    require(ids && counts && timing && controls, "cannot create experiment outputs");
    counts << "key\ttiles\tqueries\thits\tbuild_nodes\tbuild_leaves\trefit_nodes\trefit_leaves\n";
    timing << "tiles\tstrategy\tsample\tbatches\tsweep_ns\tbuild_ns\trefit_ns\tpad_ns\tfilter_ns\torder_ns\ttotal_ns\n";
    run_controls(controls);
    for (const int side : {1, 2, 4}) {
        const Fixture input = side == 1 ? fixture : tiled(fixture, side);
        verify(input, side * side, ids, counts);
        benchmark(input, side * side, timing);
    }
    require(ids && counts && timing && controls, "experiment output failure");
}
