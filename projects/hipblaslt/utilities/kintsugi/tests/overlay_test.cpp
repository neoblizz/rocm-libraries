// Copyright Advanced Micro Devices, Inc., or its affiliates.
// SPDX-License-Identifier: MIT

#include "TuningCacheStore.hpp"
#include "client_process.hpp"

#include <cstdlib>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>

using namespace TensileLite;

namespace
{
    const TuningRowTypes types{"f16_r", "f16_r", "f16_r", "f16_r", "f32_r"};
    const std::string    build(11, 'b');

    void check(bool passed, const std::string& label)
    {
        if(!passed)
            throw std::runtime_error(label);
    }

    ProblemOverride problem()
    {
        ProblemOverride key;
        key.m = key.colStrideA = key.colStrideC = key.colStrideD = 64;
        key.n = key.k = key.colStrideB = 128;
        key.batchSize                  = 1;
        key.archName                   = "gfx942";
        key.cuCount                    = 304;
        key.inputTypeA = key.inputTypeB = key.outputTypeC = key.outputTypeD
            = rocisa::DataType::Half;
        key.computeType = rocisa::DataType::Float;
        return key;
    }

    TunedEntry incumbent()
    {
        TunedEntry entry;
        entry.solutionIndex = 17;
        entry.kernelName    = "original";
        entry.solutionName  = "solution";
        entry.budgetMs      = 0;
        entry.search        = TuningSearch{};
        return entry;
    }

    TuningOverlay winner()
    {
        TuningOverlay edit;
        edit.solutionUid   = 0xf0123456789abcdeULL;
        edit.setting       = {0, kTunableParameters.front().minimum};
        edit.measurementSha256 = std::string(64, 'a');
        edit.gitSha        = std::string(40, 'b');
        edit.baselineMedianUs  = 10;
        edit.editedMedianUs    = 9.123456789012345;
        edit.noiseFloorPct = 1;
        edit.dispersionLog = 0.02;
        edit.gpuSku        = "TEST";
        edit.pciDevice     = "0x74a9";
        edit.pciRevision   = "0x00";
        edit.powerCapW     = 750;
        edit.vbios         = "TEST-1";
        edit.rocmVersion   = "7.2.0";
        return edit;
    }

    TunedEntry readEntry(const std::string& csv, bool enabled, const std::string& stamp = build)
    {
        OverrideMap        map;
        std::istringstream input(csv);
        check(loadTuningRows(input, map, stamp, enabled).accepted == 1, "lost cache row");
        auto found = map.find(problem());
        check(found.size() == 1, "lost incumbent");
        return found.front();
    }

    TunedEntry readRow(const std::string& csv, bool enabled, const std::string& stamp = build)
    {
        auto entry = readEntry(csv, enabled, stamp);
        check(entry.sameIdentity(incumbent()), "changed incumbent");
        return entry;
    }

    std::string replaceCell(std::string csv, const std::string& column, const std::string& value)
    {
        const auto end   = csv.find('\n');
        const auto index = csv.substr(0, end).find("," + column + ",");
        check(index != std::string::npos, column);
        size_t start = end + 1;
        for(size_t pos = 0; pos <= index; ++pos)
            if(csv[pos] == ',')
                start = csv.find(',', start) + 1;
        return csv.replace(start, csv.find(',', start) - start, value);
    }

    void testStore()
    {
        auto noisy          = winner();
        noisy.noiseFloorPct = 0;
        check(!noisy.valid(), "zero delivery floor");
        noisy               = winner();
        noisy.dispersionLog = 1.2;
        check(!noisy.valid(), "measured noise exceeds gain");
        auto entry         = incumbent();
        entry.winnerTimeUs = winner().editedMedianUs;
        const auto bare    = formatTuningRow(problem(), types, entry, build);
        check(bare.find("overlay_schema") == std::string::npos, "default writer changed");
        check(!readRow(bare, true).overlay, "bare cache row became an edit");
        entry.overlay  = std::make_shared<TuningOverlay>(winner());
        check(formatTuningRow(problem(), types, entry, build) == bare, "search became an edit");
        entry.search.reset();
        const auto csv = formatTuningRow(problem(), types, entry, build);
        const auto off = readRow(csv, false);
        check(!off.overlay && off.sameIdentity(incumbent()) && !off.search
                  && off.winnerTimeUs == entry.winnerTimeUs,
              "disabled reader did not retain the unmodified incumbent");
        check(csv.find("search_workspace") == std::string::npos, "invented a tuning search");
        const auto parsed = readRow(csv, true);
        check(parsed.overlay && parsed.overlay->setting.parameter == 0
                  && parsed.overlay->setting.value == winner().setting.value
                  && parsed.overlay->solutionUid == winner().solutionUid
                  && !parsed.overlay->bitwiseOk
                  && parsed.overlay->editedMedianUs == winner().editedMedianUs,
              "override round trip");
        check(formatTuningRow(problem(), types, parsed, build) == csv, "unstable row format");
        check(!readRow(csv, true, "").overlay, "unknown build");
        check(!readRow(csv, true, "abababab").overlay, "different build");
        check(!readRow(csv, true, "b").overlay, "short build stamp");
        check(readRow(csv, true, winner().gitSha).overlay != nullptr, "full git SHA");
        for(const auto& [column, value] :
            std::map<std::string, std::string>{{"overlay_schema", "2"},
                                               {kTunableParameters.front().cacheColumn, "65537"},
                                               {kTunableParameters.back().cacheColumn, "4"},
                                               {"measurement_sha256", ""},
                                               {"git_sha", "x"},
                                               {"gpu_sku", ""},
                                               {"pci_device", ""},
                                               {"pci_revision", ""},
                                               {"power_cap_w", "-1"},
                                               {"vbios", ""},
                                               {"baseline_median_us", "nan"},
                                               {"edited_median_us", "9.9"},
                                               {"noise_floor_pct", "1junk"},
                                               {"bitwise_ok", "0"},
                                               {"verifier", "mock"}})
            check(!readRow(replaceCell(csv, column, value), true).overlay, "accepted " + column);

        for(const auto& [column, value] :
            std::map<std::string, std::string>{{kTunableParameters.front().cacheColumn, "13"},
                                               {"solution_uid", "1"},
                                               {"solution_index", "18"},
                                               {"kernel_name", "other"},
                                               {"solution_name", "new"},
                                               {"required_workspace", "64"},
                                               {"us", "9"},
                                               {"measurement_sha256", std::string(64, 'd')},
                                               {"git_sha", std::string(40, 'a')},
                                               {"gpu_sku", "OTHER"},
                                               {"pci_device", "0x74a0"},
                                               {"pci_revision", "0x01"},
                                               {"power_cap_w", "600"},
                                               {"baseline_median_us", "11"},
                                               {"noise_floor_pct", "2"},
                                               {"dispersion_log", "0"},
                                               {"bitwise_ok", "1"},
                                               {"rocm_version", "7.3.0"},
                                               {"vbios", "TEST-2"}})
        {
            const auto damaged  = replaceCell(csv, column, value);
            const auto fallback = readEntry(damaged, true);
            check(!fallback.overlay && fallback.sameIdentity(readEntry(damaged, false)),
                  "stale proof for " + column);
        }

        auto changedKey = problem();
        changedKey.m    = 32;
        OverrideMap        wrongKey;
        std::istringstream changedRow(replaceCell(csv, "m", "32"));
        check(loadTuningRows(changedRow, wrongKey, build, true).accepted == 1
                  && !wrongKey.find(changedKey).at(0).overlay,
              "stale key proof");

        const auto       uid = winner().solutionUid;
        ValidatedOverlay binding;
        TuningSupport    support{};
        support.fill(true);
        const auto launch
            = [&] { return binding.forLaunch(problem(), 17, "original", uid, uid, support, 16); };
        check(!binding && !launch(), "unset instance");
        check(!binding.set(problem(), off, uid, 16, 16), "disabled reader");
        check(!binding.set(problem(), parsed, uid, 16, 15), "heuristic workspace limit");
        check(!binding.set(problem(), parsed, uid + 1, 16, 16), "wrong UID at heuristic");
        check(binding.set(problem(), parsed, uid, 16, 16) && launch()
                  && launch()->setting.value == winner().setting.value,
              "supported override");
        check(!binding.forLaunch(problem(), 17, "original", 0, uid, support, 16), "explicit index");
        check(!binding.forLaunch(problem(), 17, "original", uid, uid + 1, support, 16),
              "wrong resolved UID");
        check(!binding.forLaunch(problem(), 17, "original", uid + 1, uid, support, 16),
              "wrong algo UID");
        check(!binding.forLaunch(problem(), 18, "original", uid, uid, support, 16), "wrong index");
        check(!binding.forLaunch(problem(), 17, "other", uid, uid, support, 16), "wrong kernel");
        check(!binding.forLaunch(problem(), 17, "original", uid, uid, support, 15),
              "short workspace");
        auto changed                  = problem();
        changed.uniformSummationOrder = 1;
        check(!binding.forLaunch(changed, 17, "original", uid, uid, support, 16), "stale problem");
        auto otherInstance = binding;
        binding.reset();
        check(!launch() && otherInstance, "independent approvals");
        check(!otherInstance.set(problem(), off, uid, 16, 16) && !otherInstance,
              "retained stale approval");

        const float one = 1, zero = 0;
        check(ValidatedOverlay::matchesProfile(&one, &zero, false, true), "checked scalar profile");
        check(!ValidatedOverlay::matchesProfile(&one, &zero, false, false), "distinct C and D");
        check(!ValidatedOverlay::matchesProfile(&one, &zero, true, true), "device alpha");
        check(!ValidatedOverlay::matchesProfile(&zero, &zero, false, true), "wrong alpha");
        check(!ValidatedOverlay::matchesProfile(&one, &one, false, true), "wrong beta");
        check(!ValidatedOverlay::matchesProfile(nullptr, nullptr, false, true),
              "wrong scalar types");

        auto edit      = winner();
        edit.bitwiseOk = true;
        for(size_t index = 0; index < kTunableParameters.size(); ++index)
        {
            const auto& param = kTunableParameters[index];
            edit.setting      = {index, param.minimum - 1};
            check(!edit.valid(), "below range");
            edit.setting.value = int64_t(param.maximum) + 1;
            check(!edit.valid(), "above range");
            for(int value : {param.minimum, param.maximum})
            {
                edit.setting.value = value;
                entry.overlay      = std::make_shared<TuningOverlay>(edit);
                const auto v1      = readRow(formatTuningRow(problem(), types, entry, build), true);
                check(v1.schemaVersion == TuningSchemaVersion::V1 && v1.overlay
                          && v1.overlay->setting.parameter == index
                          && v1.overlay->setting.value == value && v1.overlay->bitwiseOk == true,
                      param.name);
                check(binding.set(problem(), v1, uid, 0, 0), "approve override");
                support.fill(false);
                support[index] = true;
                check(launch(), "missing support");
                support.fill(true);
                support[index] = false;
                check(!launch(), "unsupported override");
            }
        }
    }

    void testFnuzOutput(const std::string& name, rocisa::DataType output, int32_t aux)
    {
        using hipblaslt_clients::ScopedEnv;
        ScopedEnv mode("HIPBLASLT_TUNING_MODE", "cache");
        ScopedEnv path("HIPBLASLT_TUNING_CACHE_PATH", "unused");
        auto      key         = problem();
        key.inputTypeA        = rocisa::DataType::BFloat8_fnuz;
        key.inputTypeB        = rocisa::DataType::Float8_fnuz;
        key.computeInputTypeA = static_cast<int32_t>(key.inputTypeA);
        key.computeInputTypeB = static_cast<int32_t>(key.inputTypeB);
        key.outputTypeC = key.outputTypeD = output;
        key.auxType                       = aux;
        key.epilogue                      = 4;
        key.biasType                      = 0;
        key.hasBias = key.hasScaleA = key.hasScaleB = key.hasScaleC = key.hasScaleD = true;
        key.scaleAFormat = key.scaleBFormat = 1;
        key.uniformSummationOrder           = 1;
        auto entry                          = incumbent();
        entry.search.reset();
        entry.winnerTimeUs = winner().editedMedianUs;
        entry.overlay      = std::make_shared<TuningOverlay>(winner());
        const TuningRowTypes formats{"bf8_fnuz_r", "f8_fnuz_r", name, name, "f32_r"};
        const auto           csv = formatTuningRow(key, formats, entry, build);
        for(bool enabled : {false, true})
        {
            ScopedEnv          optIn("HIPBLASLT_TUNING_OVERLAY", enabled ? "1" : nullptr);
            const auto         config = TuningModeConfig::fromEnvironment(false);
            std::istringstream input(csv);
            OverrideMap        map;
            check(loadTuningRows(input, map, build, config.overlayEnabled).accepted == 1,
                  "FNUZ cache row not loaded");
            const auto found = map.find(key);
            check(found.size() == 1 && found.front().sameIdentity(entry), "FNUZ key mismatch");
            const auto& edit = found.front().overlay;
            check(enabled ? edit && edit->setting.value == winner().setting.value
                                && edit->solutionUid == winner().solutionUid
                          : !edit,
                  "FNUZ opt-in mismatch");
        }
    }

    void testOptIn()
    {
        using hipblaslt_clients::ScopedEnv;
        ScopedEnv mode("HIPBLASLT_TUNING_MODE", "cache");
        ScopedEnv path("HIPBLASLT_TUNING_CACHE_PATH", "unused");
        ScopedEnv off("HIPBLASLT_TUNING_OVERLAY", nullptr);
        check(!TuningModeConfig::fromEnvironment(false).overlayEnabled, "overlay default");
        ScopedEnv enabled("HIPBLASLT_TUNING_OVERLAY", "1");
        check(TuningModeConfig::fromEnvironment(false).overlayEnabled, "explicit opt-in");
        check(!TuningModeConfig::fromEnvironment(true).overlayEnabled, "privileged process");
        ScopedEnv tune("HIPBLASLT_TUNING_MODE", "tune");
        check(!TuningModeConfig::fromEnvironment(false).overlayEnabled,
              "must not overlay a search");
    }

    void testCliRow(const char* path)
    {
        auto key = problem();
        key.m = key.colStrideA = key.colStrideC = key.colStrideD = 2;
        key.n                                                    = 5888;
        key.k = key.colStrideB = 32768;
        key.inputTypeA = key.inputTypeB = rocisa::DataType::BFloat8_fnuz;
        key.computeInputTypeA           = key.computeInputTypeB
            = static_cast<int32_t>(rocisa::DataType::BFloat8_fnuz);
        key.auxType      = 2;
        key.scaleAFormat = key.scaleBFormat = 1;
        key.epilogue                        = 4;
        key.hasBias = key.hasScaleA = key.hasScaleB = true;
        key.uniformSummationOrder                   = 1;
        std::ifstream input(path);
        OverrideMap   map;
        check(loadTuningRows(input, map, std::string(11, 'a'), true).accepted == 1,
              "CLI row not loaded");
        const auto found = map.find(key);
        check(found.size() == 1 && found.front().solutionIndex == 2219 && found.front().overlay
                  && found.front().overlay->solutionUid == 849798722102ULL
                  && found.front().overlay->setting.parameter == 0
                  && found.front().overlay->setting.value == winner().setting.value
                  && found.front().overlay->editedMedianUs == 9,
              "CLI key or runtime edit mismatch");
    }
}

int main(int argc, char** argv)
try
{
    testStore();
    testOptIn();
    testFnuzOutput("f8_fnuz_r", rocisa::DataType::Float8_fnuz, 1000);
    testFnuzOutput("bf8_fnuz_r", rocisa::DataType::BFloat8_fnuz, 1001);
    if(argc == 2)
        testCliRow(argv[1]);
    std::cout << "overlay store, opt-in and fallback passed\n";
}
catch(const std::exception& error)
{
    std::cerr << error.what() << '\n';
    return 1;
}
