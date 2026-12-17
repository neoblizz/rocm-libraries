// Usage: built by splitcost.model against the pinned native analytical backend.
#include <nanobind/nanobind.h>
#include <nanobind/stl/optional.h>

#include "service.hpp"

NB_MODULE(_splitcost, module) {
  using namespace origami::gemm;
  nanobind::class_<split_service_t>(module, "split_service_t")
      .def(nanobind::init<origami::hardware_t::architecture_t, double, double, double>());
  module.def("native_post", &native_post_cycles);
  module.def("estimate", &estimate_with_split_cost, nanobind::arg("problem"), nanobind::arg("hardware"),
             nanobind::arg("config"), nanobind::arg("options"), nanobind::arg("service") = nanobind::none());
}
