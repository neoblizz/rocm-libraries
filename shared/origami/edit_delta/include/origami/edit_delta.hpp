#pragma once

#include <map>
#include <string>
#include <string_view>

#include "origami/hardware.hpp"
#include "origami/types.hpp"

namespace origami::edit_delta {

enum class status_t { ok, unsupported, error };

struct result_t {
  status_t status = status_t::unsupported;
  std::string detail;
  double base_us             = 0;
  double edit_us             = 0;
  double predicted_delta_pct = 0;
};

struct backend_t {
  std::string kind;
  double eval_ms_median = 0;
  std::string accuracy_ref;
  double (*evaluate_us)(const problem_t&, const hardware_t&, config_t)                   = nullptr;
  const char* (*unsupported_reason)(const hardware_t&, const config_t&, const config_t&) = nullptr;
};

using registry_t = std::map<std::string, backend_t, std::less<>>;

ORIGAMI_EXPORT const registry_t& backends();

ORIGAMI_EXPORT result_t score(const problem_t& problem,
                              const hardware_t& hardware,
                              const config_t& base,
                              const config_t& edited,
                              std::string_view backend   = "origami-analytical",
                              const registry_t& registry = backends());

/// Compare the incumbent with the same solution after a structural edit, such as a
/// different tile. Both kernels take the same launch. A backend that reads no field
/// the edit changes reports the edit as unsupported instead of predicting no change.
ORIGAMI_EXPORT result_t score_kernels(const problem_t& problem,
                                      const hardware_t& hardware,
                                      const config_t& base,
                                      const config_t& edited,
                                      std::string_view backend   = "origami-analytical",
                                      const registry_t& registry = backends());

}  // namespace origami::edit_delta
