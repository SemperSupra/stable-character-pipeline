#include "swept_filter_r24.inc"

#include <iterator>

constexpr int side = 4;
constexpr int tiles = side * side;
constexpr int frames = 4;

enum class Layout { coherent, tile_permutation, primitive_permutation };
enum class Policy { full, rebuild, refit, transition };

const std::array layouts{Layout::coherent, Layout::tile_permutation, Layout::primitive_permutation};
const std::array policies{Policy::full, Policy::rebuild, Policy::refit, Policy::transition};

const char* label(Layout layout) {
    switch (layout) {
        case Layout::coherent: return "coherent";
        case Layout::tile_permutation: return "tile_permutation";
        case Layout::primitive_permutation: return "primitive_permutation";
    }
    throw std::runtime_error("unknown layout");
}

const char* label(Policy policy) {
    switch (policy) {
        case Policy::full: return "cartesian";
        case Policy::rebuild: return "rebuild";
        case Policy::refit: return "refit";
        case Policy::transition: return "transition";
    }
    throw std::runtime_error("unknown policy");
}

struct IndexedPrimitive {
    std::array<int, 3> vertex_ids;
    int arity;
};

struct IndexedMotion {
    std::vector<IndexedPrimitive> primitives;
    std::vector<Motion> vertices;
};

struct MotionGroup {
    IndexedMotion left, right;
    std::vector<int> right_to_coherent;
};

struct State {
    int begin, end;
    std::array<MotionGroup, 3> groups;
};

struct Cohort {
    Layout layout;
    const std::vector<double>& margins;
    std::array<State, frames> states;
};

template <std::size_t Arity>
IndexedMotion copy_motion(const std::vector<Motion>& source,
                          const std::vector<std::array<int, Arity>>& indices) {
    IndexedMotion copy;
    copy.primitives.reserve(indices.size());
    copy.vertices.reserve(indices.size() * Arity);
    for (const auto& primitive : indices) {
        IndexedPrimitive added{{}, Arity};
        for (std::size_t i = 0; i < Arity; ++i) {
            added.vertex_ids[i] = copy.vertices.size();
            copy.vertices.push_back(source[primitive[i]]);
        }
        copy.primitives.push_back(added);
    }
    return copy;
}

std::vector<std::array<int, 1>> vertex_ids(std::size_t size) {
    std::vector<std::array<int, 1>> ids(size);
    for (std::size_t i = 0; i < size; ++i) { ids[i][0] = i; }
    return ids;
}

Cohort make_base(const Fixture& fixture) {
    const auto& [body, sleeve] = fixture.topology;
    const auto body_vertices = vertex_ids(body.vertices);
    const auto sleeve_vertices = vertex_ids(sleeve.vertices);
    Cohort result{Layout::coherent, fixture.margins, {}};
    require(fixture.intervals.size() == frames, "R24 interval count changed");
    for (int i = 0; i < frames; ++i) {
        const auto& interval = fixture.intervals[i];
        const auto& [b, s] = interval.meshes;
        auto& state = result.states[i];
        state.begin = interval.begin;
        state.end = interval.end;
        state.groups = {{
            {copy_motion(s, sleeve_vertices), copy_motion(b, body.faces), {}},
            {copy_motion(b, body_vertices), copy_motion(s, sleeve.faces), {}},
            {copy_motion(s, sleeve.edges), copy_motion(b, body.edges), {}},
        }};
        for (auto& group : state.groups) {
            group.right_to_coherent.resize(group.right.primitives.size());
            std::iota(group.right_to_coherent.begin(), group.right_to_coherent.end(), 0);
        }
    }
    return result;
}

int reverse_tile_bits(int tile) {
    return ((tile & 1) << 3) | ((tile & 2) << 1) | ((tile & 4) >> 1) | ((tile & 8) >> 3);
}

Cohort permute(const Cohort& coherent, Layout layout) {
    Cohort result = coherent;
    result.layout = layout;
    for (int i = 1; i < frames; ++i) {
        for (int g = 0; g < 3; ++g) {
            auto& target = result.states[i].groups[g];
            const auto& source = coherent.states[i].groups[g].right;
            const int size = source.primitives.size();
            const int stride = size / tiles;
            require(size == stride * tiles && stride > 0, "source primitive tile stride");
            std::vector<bool> used(size, false);
            for (int id = 0; id < size; ++id) {
                const int tile = id / stride;
                const int local = id % stride;
                const int physical_tile = layout == Layout::tile_permutation
                    ? reverse_tile_bits(tile)
                    : tile ^ ((5 * local + local / 16) & (tiles - 1));
                const int source_id = physical_tile * stride + local;
                require(!used[source_id], "primitive relocation must be bijective");
                used[source_id] = true;
                target.right_to_coherent[id] = source_id;
                const auto& a = target.right.primitives[id];
                const auto& b = source.primitives[source_id];
                require(a.arity == b.arity, "relocation arity changed");
                for (int vertex = 0; vertex < a.arity; ++vertex) {
                    target.right.vertices[a.vertex_ids[vertex]] = source.vertices[b.vertex_ids[vertex]];
                }
            }
        }
    }
    return result;
}

std::vector<Box> sweep(const IndexedMotion& motion) {
    std::vector<Box> boxes;
    boxes.reserve(motion.primitives.size());
    for (const auto& primitive : motion.primitives) {
        const auto& origin = motion.vertices[primitive.vertex_ids[0]];
        Box box = united({origin.first, origin.first}, {origin.last, origin.last});
        for (int v = 1; v < primitive.arity; ++v) {
            const auto& point = motion.vertices[primitive.vertex_ids[v]];
            box = united(box, united({point.first, point.first}, {point.last, point.last}));
        }
        boxes.push_back(box);
    }
    return boxes;
}

void update_tree(Tree& tree, const std::vector<Box>& right, int frame, Policy policy) {
    if (frame == 0 || policy == Policy::rebuild || (frame == 1 && policy == Policy::transition)) {
        tree = Tree{};
        tree.build(right);
    } else {
        tree.refit(right);
    }
}

using Canonical = std::array<std::array<std::array<Pairs, 3>, 3>, frames>;

void verify_layout(const Cohort& fixture, Canonical& canonical, std::ostream& ids,
                   std::ostream& census, std::ostream& controls) {
    std::array<Tree, 3> rebuild, refit, transition, stale;
    std::size_t stale_missing = 0;
    for (int frame = 0; frame < frames; ++frame) {
        for (int g = 0; g < 3; ++g) {
            const auto& group = fixture.states[frame].groups[g];
            const auto left = sweep(group.left);
            const auto right = sweep(group.right);
            update_tree(rebuild[g], right, frame, Policy::rebuild);
            update_tree(refit[g], right, frame, Policy::refit);
            update_tree(transition[g], right, frame, Policy::transition);
            if (frame == 0) { stale[g].build(right); }
            for (int m = 0; m < 3; ++m) {
                const double margin = fixture.margins[m];
                const auto a = pad_boxes(left, margin);
                const auto b = pad_boxes(right, margin);
                const auto full = cartesian(a, b);
                const std::string key = std::string(label(fixture.layout)) + ":"
                    + std::to_string(fixture.states[frame].begin) + "-"
                    + std::to_string(fixture.states[frame].end) + ":"
                    + std::to_string(m) + ":" + group_names[g];
                census << key << '\t' << frame << '\t' << a.size() * b.size() << '\t' << full.size();
                for (const auto* tree : {&rebuild[g], &refit[g], &transition[g]}) {
                    Counters count;
                    auto selected = tree->query<true>(a, b, tree->padded_nodes(margin), count);
                    std::sort(selected.begin(), selected.end());
                    if (selected != full) { throw std::runtime_error("candidate ID mismatch " + key); }
                    census << '\t' << count.nodes << '\t' << count.leaves;
                }
                census << '\n';
                Pairs physical;
                physical.reserve(full.size());
                for (const auto& [u, v] : full) {
                    ids << key << ':' << u << ':' << v << '\n';
                    physical.emplace_back(u, group.right_to_coherent[v]);
                }
                std::sort(physical.begin(), physical.end());
                if (fixture.layout == Layout::coherent) {
                    canonical[frame][g][m] = std::move(physical);
                } else if (canonical[frame][g][m] != physical) {
                    throw std::runtime_error("physical candidate set changed " + key);
                }
                if (frame == 1 && fixture.layout != Layout::coherent) {
                    Counters unused;
                    auto rejected = stale[g].query<false>(a, b, stale[g].padded_nodes(margin), unused);
                    std::sort(rejected.begin(), rejected.end());
                    Pairs missing;
                    std::set_difference(full.begin(), full.end(), rejected.begin(), rejected.end(),
                                        std::back_inserter(missing));
                    stale_missing += missing.size();
                }
            }
        }
    }
    if (fixture.layout != Layout::coherent) {
        require(stale_missing > 0, "stale topology negative failed to produce a miss");
        controls << label(fixture.layout) << "_stale_bounds_misses\t" << stale_missing << '\n';
    }
}

struct Sample {
    std::array<Stages, frames> stages;
    std::array<std::int64_t, frames> total{};
    std::uint64_t checksum = 0;
};

Sample measure(const Cohort& fixture, Policy policy) {
    Sample sample{};
    std::array<Tree, 3> trees;
    const bool hierarchy = policy != Policy::full;
    for (int frame = 0; frame < frames; ++frame) {
        const auto frame_start = Clock::now();
        auto& stages = sample.stages[frame];
        const auto& state = fixture.states[frame];
        for (int g = 0; g < 3; ++g) {
            auto start = Clock::now();
            const auto a = sweep(state.groups[g].left);
            const auto b = sweep(state.groups[g].right);
            stages.sweep += elapsed(start);
            auto& tree = trees[g];
            if (hierarchy) {
                start = Clock::now();
                update_tree(tree, b, frame, policy);
                if (frame == 0 || policy == Policy::rebuild || (frame == 1 && policy == Policy::transition)) {
                    stages.build += elapsed(start);
                } else {
                    stages.refit += elapsed(start);
                }
            }
            for (double margin : fixture.margins) {
                start = Clock::now();
                const auto left = pad_boxes(a, margin);
                const auto right = pad_boxes(b, margin);
                const auto nodes = hierarchy ? tree.padded_nodes(margin) : std::vector<Box>{};
                stages.pad += elapsed(start);
                Counters unused;
                start = Clock::now();
                auto result = hierarchy ? tree.query<false>(left, right, nodes, unused) : cartesian(left, right);
                stages.filter += elapsed(start);
                if (hierarchy) {
                    start = Clock::now();
                    std::sort(result.begin(), result.end());
                    stages.order += elapsed(start);
                }
                sample.checksum += result.size();
                if (!result.empty()) {
                    sample.checksum += result.front().first + result.back().second;
                }
            }
        }
        sample.total[frame] = elapsed(frame_start);
    }
    return sample;
}

int main(int argc, char** argv) {
    static_assert(std::numeric_limits<double>::is_iec559, "IEEE-754 binary64 required");
    require(std::fegetround() == FE_TONEAREST && argc == 3, "usage: refit_study FIXTURE LABEL");
    const auto fixture = read_fixture(argv[1]);
    const std::string output = argv[2];
    std::ofstream native_anchor(output + "-native-anchor.txt");
    std::ofstream ids(output + "-candidate-ids.txt");
    std::ofstream controls(output + "-controls.txt");
    std::ofstream census(output + "-counts.tsv");
    std::ofstream timing(output + "-timing.tsv");
    require(native_anchor && ids && controls && census && timing, "cannot create experiment outputs");
    census << "key\tframe\tqueries\thits\trebuild_nodes\trebuild_leaves\trefit_nodes\trefit_leaves"
              "\ttransition_nodes\ttransition_leaves\n";
    timing << "layout\tpolicy\tsample\tframe\tsweep_ns\tbuild_ns\trefit_ns\tpad_ns\tfilter_ns\torder_ns"
              "\tinterval_ns\tsequence_ns\n";
    run_controls(controls);
    verify(fixture, 1, native_anchor, controls);

    const auto tiled_fixture = tiled(fixture, side);
    const auto coherent = make_base(tiled_fixture);
    const std::array cases{coherent, permute(coherent, layouts[1]), permute(coherent, layouts[2])};
    Canonical canonical;
    std::array<std::uint64_t, 3> checksum{};
    for (std::size_t i = 0; i < cases.size(); ++i) {
        const auto& cohort = cases[i];
        verify_layout(cohort, canonical, ids, census, controls);
        checksum[i] = measure(cohort, Policy::full).checksum;
        for (const auto policy : policies) {
            require(measure(cohort, policy).checksum == checksum[i], "warmup candidate checksum");
        }
    }
    for (int sample = 0; sample < 15; ++sample) {
        for (std::size_t c = 0; c < cases.size(); ++c) {
            const auto index = (sample + c) % cases.size();
            const auto& cohort = cases[index];
            for (std::size_t p = 0; p < policies.size(); ++p) {
                const auto policy = policies[(sample + p) % policies.size()];
                const auto start = Clock::now();
                const auto values = measure(cohort, policy);
                const auto sequence = elapsed(start);
                require(values.checksum == checksum[index], "measured candidate checksum");
                for (int frame = 0; frame < frames; ++frame) {
                    const auto& t = values.stages[frame];
                    timing << label(cohort.layout) << '\t' << label(policy) << '\t' << sample << '\t' << frame
                           << '\t' << t.sweep << '\t' << t.build << '\t' << t.refit << '\t' << t.pad
                           << '\t' << t.filter << '\t' << t.order << '\t' << values.total[frame]
                           << '\t' << sequence << '\n';
                }
            }
        }
    }
    require(native_anchor && ids && controls && census && timing, "experiment output failure");
}
