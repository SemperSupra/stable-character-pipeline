#include "swept_filter_r24.inc"

#include <iterator>

constexpr std::array sides{'l', 'r'};
constexpr std::array footwear_groups{"skin_v-shoe_f", "shoe_v-skin_f", "ee"};
constexpr std::array<double, 2> footwear_margins{0.0, .002};
constexpr int pose_count = 9;
constexpr int trials = 15;
constexpr int batches = 4;
constexpr std::array modes{Strategy::cartesian, Strategy::bvh_build, Strategy::bvh_refit};

PrimitiveIndex read_topology(std::istream& input) {
    int vertices = 0, faces = 0, edges = 0;
    require(static_cast<bool>(input >> vertices >> faces >> edges)
            && vertices > 0 && faces > 0 && edges > 0, "missing indexed primitive census");
    PrimitiveIndex result{vertices, {}, {}};
    result.faces.resize(faces);
    result.edges.resize(edges);
    const auto read = [&](auto& collection) {
        for (auto& primitive : collection) {
            for (int& v : primitive) {
                require(static_cast<bool>(input >> v) && v >= 0 && v < vertices, "native primitive index");
            }
        }
    };
    read(result.faces);
    read(result.edges);
    return result;
}

std::array<Fixture, 2> read_footwear(const char* path) {
    std::ifstream input(path);
    std::array<Fixture, 2> result;
    for (std::size_t j = 0; j < sides.size(); ++j) {
        auto& fixture = result[j];
        fixture.margins.assign(footwear_margins.begin(), footwear_margins.end());
        char side = '\0';
        require(static_cast<bool>(input >> side) && side == sides[j], "stable side order");
        for (auto& topology : fixture.topology) { topology = read_topology(input); }
        std::array<std::array<std::vector<V>, 2>, pose_count> poses;
        for (std::size_t p = 0; p < poses.size(); ++p) {
            int tick = -1;
            require(static_cast<bool>(input >> tick) && tick == static_cast<int>(p), "stable sample tick order");
            for (std::size_t mesh = 0; mesh < fixture.topology.size(); ++mesh) {
                poses[p][mesh].resize(fixture.topology[mesh].vertices);
                for (auto& coordinates : poses[p][mesh]) {
                    for (double& value : coordinates) {
                        require(static_cast<bool>(input >> value) && std::isfinite(value), "invalid world coordinate");
                    }
                }
            }
        }
        for (int lo = 0; lo < pose_count - 1; ++lo) {
            Interval interval{lo, lo + 1, {}};
            for (std::size_t mesh = 0; mesh < fixture.topology.size(); ++mesh) {
                for (int v = 0; v < fixture.topology[mesh].vertices; ++v) {
                    interval.meshes[mesh].push_back({poses[lo][mesh][v], poses[lo + 1][mesh][v]});
                }
            }
            fixture.intervals.push_back(std::move(interval));
        }
    }
    std::string extra;
    require(!(input >> extra) && input.eof(), "unexpected trailing motion data");
    return result;
}

std::array<Group, 3> pair_footwear(const BoundSets& skin, const BoundSets& shoe) {
    return {{{skin.vertices, shoe.faces}, {shoe.vertices, skin.faces}, {skin.edges, shoe.edges}}};
}

void verify_side(const Fixture& fixture, char side, std::ostream& ids,
                 std::ostream& census, std::ostream& controls) {
    std::array<Tree, 3> refits, stale;
    std::size_t stale_misses = 0;
    for (const auto& interval : fixture.intervals) {
        const auto geometry = bounds(fixture, interval);
        const auto paired = pair_footwear(geometry[0], geometry[1]);
        for (std::size_t g = 0; g < paired.size(); ++g) {
            const auto& [left, right] = paired[g];
            Tree fresh;
            fresh.build(right);
            if (interval.begin == 0) {
                refits[g].build(right);
                stale[g].build(right);
            } else {
                refits[g].refit(right);
            }
            for (std::size_t m = 0; m < footwear_margins.size(); ++m) {
                const double margin = footwear_margins[m];
                const auto a = pad_boxes(left, margin);
                const auto b = pad_boxes(right, margin);
                const auto complete = cartesian(a, b);
                Counters fresh_count, refit_count, stale_count;
                auto rebuilt = fresh.query<true>(a, b, fresh.padded_nodes(margin), fresh_count);
                auto refit = refits[g].query<true>(a, b, refits[g].padded_nodes(margin), refit_count);
                auto wrong = stale[g].query<true>(a, b, stale[g].padded_nodes(margin), stale_count);
                std::sort(rebuilt.begin(), rebuilt.end());
                std::sort(refit.begin(), refit.end());
                std::sort(wrong.begin(), wrong.end());
                const std::string key = std::string(1, side) + ":" + std::to_string(interval.begin) + "-"
                    + std::to_string(interval.end) + ":" + std::to_string(m) + ":" + footwear_groups[g];
                if (complete != rebuilt || complete != refit) { throw std::runtime_error("ID mismatch " + key); }
                require(std::includes(complete.begin(), complete.end(), wrong.begin(), wrong.end()),
                        "invalid stale query produced extraneous candidates");
                Pairs missing;
                std::set_difference(complete.begin(), complete.end(), wrong.begin(), wrong.end(),
                                    std::back_inserter(missing));
                stale_misses += missing.size();
                if (interval.begin == 0) { require(missing.empty(), "bootstrap stale control mismatch"); }
                if (!missing.empty()) {
                    controls << "stale\t" << key << '\t' << missing.size() << '\t'
                             << key << ':' << missing.front().first << ':' << missing.front().second << '\n';
                }
                for (const auto& [u, v] : complete) {
                    ids << key << ':' << u << ':' << v << '\n';
                }
                census << key << '\t' << left.size() << '\t' << right.size() << '\t' << a.size() * b.size()
                       << '\t' << complete.size() << '\t' << fresh_count.nodes << '\t' << fresh_count.leaves
                       << '\t' << refit_count.nodes << '\t' << refit_count.leaves << '\t'
                       << stale_count.nodes << '\t' << stale_count.leaves << '\t' << missing.size() << '\n';
            }
        }
    }
    controls << "stale_total\t" << side << '\t' << stale_misses << '\n';
}

std::uint64_t measure(const std::array<Fixture, 2>& fixtures, Strategy strategy, Stages& times) {
    std::uint64_t checksum = 0;
    const bool hierarchy = strategy != Strategy::cartesian;
    for (const auto& fixture : fixtures) {
        std::array<Tree, 3> trees;
        for (const auto& interval : fixture.intervals) {
            auto start = Clock::now();
            const auto geometry = bounds(fixture, interval);
            times.sweep += elapsed(start);
            const auto paired = pair_footwear(geometry[0], geometry[1]);
            for (std::size_t group = 0; group < paired.size(); ++group) {
                const auto& [left, right] = paired[group];
                auto& tree = trees[group];
                if (hierarchy) {
                    start = Clock::now();
                    if (interval.begin == 0 || strategy == Strategy::bvh_build) {
                        tree = Tree{};
                        tree.build(right);
                        times.build += elapsed(start);
                    } else {
                        tree.refit(right);
                        times.refit += elapsed(start);
                    }
                }
                for (const double margin : footwear_margins) {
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
    }
    return checksum;
}

void benchmark(const std::array<Fixture, 2>& fixtures, std::ostream& timing) {
    Stages warmup;
    const auto expected = measure(fixtures, Strategy::cartesian, warmup);
    for (const auto mode : modes) {
        require(measure(fixtures, mode, warmup) == expected, "warmup candidate checksum");
    }
    for (int trial = 0; trial < trials; ++trial) {
        for (std::size_t order = 0; order < modes.size(); ++order) {
            const auto mode = modes[(trial + order) % modes.size()];
            Stages costs;
            std::uint64_t checksum = 0;
            const auto start = Clock::now();
            for (int batch = 0; batch < batches; ++batch) { checksum += measure(fixtures, mode, costs); }
            const auto total = elapsed(start);
            require(checksum == batches * expected, "timed candidate checksum");
            timing << name(mode) << '\t' << trial << '\t' << batches << '\t' << costs.sweep << '\t'
                   << costs.build << '\t' << costs.refit << '\t' << costs.pad << '\t' << costs.filter
                   << '\t' << costs.order << '\t' << total << '\n';
        }
    }
}

int main(int argc, char** argv) {
    static_assert(std::numeric_limits<double>::is_iec559, "IEEE-754 binary64 required");
    require(std::fegetround() == FE_TONEAREST && argc == 3, "usage: footwear INPUT LABEL");
    const auto fixtures = read_footwear(argv[1]);
    const std::string output = argv[2];
    std::ofstream ids(output + "-candidate-ids.tsv"), census(output + "-counts.tsv");
    std::ofstream controls(output + "-controls.txt"), timing(output + "-timing.tsv");
    require(ids && census && controls && timing, "outputs unavailable");
    census << "key\tleft\tright\tqueries\thits\trebuild_nodes\trebuild_leaves\trefit_nodes\trefit_leaves"
              "\tstale_nodes\tstale_leaves\tstale_missing\n";
    timing << "strategy\ttrial\tbatches\tsweep_ns\tbuild_ns\trefit_ns\tpad_ns\tfilter_ns\torder_ns\ttotal_ns\n";
    run_controls(controls);
    for (std::size_t side = 0; side < sides.size(); ++side) {
        verify_side(fixtures[side], sides[side], ids, census, controls);
    }
    benchmark(fixtures, timing);
    require(ids && census && controls && timing, "output stream failed");
}
