// Usage: built by kstart.model against the isolated static Origami library.
#include <nanobind/nanobind.h>
#include <nanobind/stl/optional.h>

#include "kstart.hpp"

NB_MODULE(_kstart, module) {
  using namespace origami::gemm;
  nanobind::class_<kstart_estimate_t>(module, "kstart_estimate_t")
      .def_ro("estimate", &kstart_estimate_t::estimate)
      .def_ro("spread", &kstart_estimate_t::spread);
  module.def("estimate", &estimate_with_kstart, nanobind::arg("problem"), nanobind::arg("hardware"),
             nanobind::arg("config"), nanobind::arg("options"), nanobind::arg("log_rate") = nanobind::none());
}
