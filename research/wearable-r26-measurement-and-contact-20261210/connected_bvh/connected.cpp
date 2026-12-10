#include "swept_filter_r24.inc"

#include <iomanip>
#include <iterator>
#include <set>

constexpr int rows = 12;
constexpr int columns = 48;
constexpr int poses = 6;
constexpr int windows = poses - 1;
constexpr int trials = 13;
constexpr std::array<double, 3> margins{0, .002, .010};
constexpr std::array<double, poses> coherent{0, 0, 1.0 / 1024, 2.0 / 1024, 2.0 / 1024, 2.0 / 1024};
constexpr std::array<double, poses> adverse{0, 0, 1, 2.5, 2.5, 2.5};
constexpr std::array<int, rows + 1> bands{-1, -1, -1, 1, 1, 1, -1, -1, -1, 1, 1, 1, 1};
constexpr std::array<double, 4> elevation{0, 2.0 / 1024, 8.0 / 1024, 16.0 / 1024};
constexpr std::array layout_names{"coherent", "adverse"};

using Geometry = std::array<std::array<std::vector<V>, 2>, poses>;
struct Layout { Geometry samples; Fixture fixture; };

PrimitiveIndex grid() {
    PrimitiveIndex result{(rows + 1) * (columns + 1), {}, {}};
    std::set<std::array<int, 2>> edges;
    for (int row = 0; row < rows; ++row) {
        for (int column = 0; column < columns; ++column) {
            const int a = row * (columns + 1) + column;
            const int b = a + 1, c = b + columns + 1, d = c - 1;
            for (const std::array<int, 3> face : {std::array{a,b,c}, std::array{a,c,d}}) {
                result.faces.push_back(face);
                for (int i = 0; i < 3; ++i) {
                    const auto [low, high] = std::minmax(face[i], face[(i + 1) % 3]);
                    edges.insert({low, high});
                }
            }
        }
    }
    result.edges.assign(edges.begin(), edges.end());
    return result;
}

Layout generate(const PrimitiveIndex& grid, const std::array<double,poses>& shifts) {
    Layout layout{{}, {{margins.begin(), margins.end()}, {grid, grid}, {}}};
    for (int frame = 0; frame < poses; ++frame) {
        for (int mesh = 0; mesh < 2; ++mesh) {
            auto& points = layout.samples[frame][mesh];
            for (int row = 0; row <= rows; ++row) {
                for (int column = 0; column <= columns; ++column) {
                    points.push_back({
                        column / 64.0 + mesh / 256.0 + frame / 256.0 + shifts[frame] * bands[row],
                        row / 64.0 + frame / 512.0,
                        mesh ? elevation[row % 4] + (frame % 2) / 1024.0 : 0.0,
                    });
                }
            }
        }
    }
    for (int frame = 0; frame < windows; ++frame) {
        Interval motion{frame, frame + 1, {}};
        for (int mesh = 0; mesh < 2; ++mesh) {
            const auto& begin = layout.samples[frame][mesh];
            const auto& end = layout.samples[frame + 1][mesh];
            for (int v = 0; v < grid.vertices; ++v) {
                motion.meshes[mesh].push_back({begin[v], end[v]});
            }
        }
        layout.fixture.intervals.push_back(std::move(motion));
    }
    return layout;
}

void export_geometry(const PrimitiveIndex& grid, const std::array<Layout,2>& layouts,
                     std::ostream& topology, std::ostream& geometry) {
    topology << "kind\tid\ta\tb\tc\n";
    for (std::size_t i = 0; i < grid.faces.size(); ++i) {
        const auto [a,b,c] = grid.faces[i];
        topology << "f\t" << i << '\t' << a << '\t' << b << '\t' << c << '\n';
    }
    for (std::size_t i = 0; i < grid.edges.size(); ++i) {
        const auto [a,b] = grid.edges[i];
        topology << "e\t" << i << '\t' << a << '\t' << b << "\t-1\n";
    }
    geometry << "layout\tpose\tmesh\tvertex\tx\ty\tz\n" << std::setprecision(17);
    for (int layout = 0; layout < 2; ++layout) {
        for (int pose = 0; pose < poses; ++pose) {
            for (int mesh = 0; mesh < 2; ++mesh) {
                for (std::size_t v = 0; v < layouts[layout].samples[pose][mesh].size(); ++v) {
                    const auto [x,y,z] = layouts[layout].samples[pose][mesh][v];
                    geometry << layout << '\t' << pose << '\t' << mesh << '\t' << v << '\t'
                             << x << '\t' << y << '\t' << z << '\n';
                }
            }
        }
    }
}

void write_id(std::ostream& stream, std::uint32_t id) {
    for (int byte = 0; byte < 4; ++byte) { stream.put(static_cast<char>((id >> (byte * 8)) & 255)); }
}

void audit(const Fixture& fixture, int layout, std::ostream& ids,
           std::ostream& census, std::ostream& controls) {
    std::array<Tree, 3> refit, stale;
    std::uint64_t stale_missing = 0;
    for (int window = 0; window < windows; ++window) {
        const auto geometry = bounds(fixture, fixture.intervals[window]);
        const auto paired = groups(geometry[0], geometry[1]);
        for (int group = 0; group < 3; ++group) {
            const auto& [left, right] = paired[group];
            Tree fresh;
            fresh.build(right);
            if (window == 0) {
                refit[group].build(right);
                stale[group].build(right);
            } else {
                refit[group].refit(right);
            }
            for (int m = 0; m < 3; ++m) {
                const auto a = pad_boxes(left, margins[m]);
                const auto b = pad_boxes(right, margins[m]);
                const auto expected = cartesian(a, b);
                const std::uint32_t key = ((layout * windows + window) * 3 + group) * 3 + m;
                Counters rebuild_count, refit_count;
                auto rebuilt = fresh.query<true>(a, b, fresh.padded_nodes(margins[m]), rebuild_count);
                auto updated = refit[group].query<true>(a, b, refit[group].padded_nodes(margins[m]), refit_count);
                std::sort(rebuilt.begin(), rebuilt.end());
                std::sort(updated.begin(), updated.end());
                if (expected != rebuilt || expected != updated) {
                    throw std::runtime_error("candidate ID mismatch at group " + std::to_string(key));
                }
                for (const auto& [l,r] : expected) {
                    write_id(ids, key);
                    write_id(ids, l);
                    write_id(ids, r);
                }
                census << key << '\t' << layout << '\t' << window << '\t' << group << '\t' << m << '\t'
                       << a.size() * b.size() << '\t' << expected.size() << '\t'
                       << rebuild_count.nodes << '\t' << rebuild_count.leaves << '\t'
                       << refit_count.nodes << '\t' << refit_count.leaves << '\n';
                if (layout == 1 && window == 3) {
                    Counters unused;
                    auto wrong = stale[group].query<false>(a, b, stale[group].padded_nodes(margins[m]), unused);
                    std::sort(wrong.begin(), wrong.end());
                    Pairs missing;
                    std::set_difference(expected.begin(), expected.end(), wrong.begin(), wrong.end(),
                                        std::back_inserter(missing));
                    stale_missing += missing.size();
                }
            }
        }
    }
    if (layout == 1) {
        require(stale_missing != 0, "stale bound negative escaped");
        controls << "adverse_w3_stale_bounds_misses\t" << stale_missing << '\n';
    }
}

struct Sample {
    std::array<Stages, windows> stages{};
    std::array<std::int64_t, windows> window_ns{};
    std::uint64_t checksum = 0;
};

Sample measure(const Fixture& fixture, Strategy strategy) {
    Sample sample;
    std::array<Tree, 3> trees;
    const bool hierarchy = strategy != Strategy::cartesian;
    for (int window = 0; window < windows; ++window) {
        const auto window_start = Clock::now();
        auto start = Clock::now();
        auto& t = sample.stages[window];
        const auto geometry = bounds(fixture, fixture.intervals[window]);
        t.sweep += elapsed(start);
        const auto paired = groups(geometry[0], geometry[1]);
        for (int group = 0; group < 3; ++group) {
            const auto& [left, right] = paired[group];
            auto& tree = trees[group];
            if (hierarchy) {
                start = Clock::now();
                if (window == 0 || strategy == Strategy::bvh_build) {
                    tree = Tree{};
                    tree.build(right);
                    t.build += elapsed(start);
                } else {
                    tree.refit(right);
                    t.refit += elapsed(start);
                }
            }
            for (const double margin : margins) {
                start = Clock::now();
                const auto a = pad_boxes(left, margin);
                const auto b = pad_boxes(right, margin);
                const auto n = hierarchy ? tree.padded_nodes(margin) : std::vector<Box>{};
                t.pad += elapsed(start);
                start = Clock::now();
                Counters unused;
                auto result = hierarchy ? tree.query<false>(a, b, n, unused) : cartesian(a, b);
                t.filter += elapsed(start);
                if (hierarchy) {
                    start = Clock::now();
                    std::sort(result.begin(), result.end());
                    t.order += elapsed(start);
                }
                sample.checksum += result.size();
                if (!result.empty()) { sample.checksum += result.front().first + result.back().second; }
            }
        }
        sample.window_ns[window] = elapsed(window_start);
    }
    return sample;
}

int main(int argc, char** argv) {
    static_assert(std::numeric_limits<double>::is_iec559, "IEEE-754 binary64 required");
    require(std::fegetround() == FE_TONEAREST && argc == 2, "usage: connected LABEL");
    const std::string label = argv[1];
    std::ofstream topology(label + "-topology.tsv"), geometry(label + "-positions.tsv");
    std::ofstream ids(label + "-candidates.bin", std::ios::binary);
    std::ofstream controls(label + "-controls.txt"), census(label + "-counts.tsv"), timing(label + "-timing.tsv");
    require(topology && geometry && ids && controls && census && timing, "cannot create experiment outputs");
    const auto index = grid();
    const std::array layouts{generate(index, coherent), generate(index, adverse)};
    export_geometry(index, layouts, topology, geometry);
    run_controls(controls);
    census << "key\tlayout\twindow\tgroup\tmargin\tqueries\thits\trebuild_nodes\trebuild_leaves"
              "\trefit_nodes\trefit_leaves\n";
    timing << "layout\tstrategy\tsample\twindow\tsweep_ns\tbuild_ns\trefit_ns\tpad_ns\tfilter_ns\torder_ns"
              "\twindow_ns\tsequence_ns\n";
    const std::array modes{Strategy::cartesian, Strategy::bvh_build, Strategy::bvh_refit};
    std::array<std::uint64_t, 2> checksums{};
    for (std::size_t i = 0; i < layouts.size(); ++i) {
        const auto& fixture = layouts[i].fixture;
        audit(fixture, i, ids, census, controls);
        checksums[i] = measure(fixture, Strategy::cartesian).checksum;
        for (const auto mode : modes) {
            require(measure(fixture, mode).checksum == checksums[i], "warmup candidate checksum");
        }
    }
    for (int trial = 0; trial < trials; ++trial) {
        for (int offset = 0; offset < 2; ++offset) {
            const int layout = (trial + offset) % 2;
            for (int order = 0; order < 3; ++order) {
                const auto mode = modes[(trial + order) % 3];
                const auto start = Clock::now();
                const auto sample = measure(layouts[layout].fixture, mode);
                const auto sequence = elapsed(start);
                require(sample.checksum == checksums[layout], "timed candidate checksum");
                for (int window = 0; window < windows; ++window) {
                    const auto& s = sample.stages[window];
                    timing << layout_names[layout] << '\t' << name(mode) << '\t' << trial << '\t' << window << '\t'
                           << s.sweep << '\t' << s.build << '\t' << s.refit << '\t' << s.pad << '\t' << s.filter
                           << '\t' << s.order << '\t' << sample.window_ns[window] << '\t' << sequence << '\n';
                }
            }
        }
    }
    require(topology && geometry && ids && controls && census && timing, "experiment output failure");
}
