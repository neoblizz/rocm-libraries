# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

# A standalone build needs only a C++ compiler, Python and nanobind.
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    cmake_minimum_required(VERSION 3.25)
    project(tensilelite-auto-gsu LANGUAGES CXX)
    find_package(Python 3.10 COMPONENTS Interpreter Development.Module REQUIRED)
    execute_process(COMMAND "${Python_EXECUTABLE}" -m nanobind --cmake_dir
        OUTPUT_VARIABLE nanobind_dir OUTPUT_STRIP_TRAILING_WHITESPACE
        COMMAND_ERROR_IS_FATAL ANY)
    find_package(nanobind CONFIG REQUIRED HINTS "${nanobind_dir}")
endif()

if(ROCISA_USE_STABLE_ABI)
    set(_abi STABLE_ABI)
endif()
nanobind_add_module(_tensilelite_gsu ${_abi} bindings.cpp)
target_compile_features(_tensilelite_gsu PRIVATE cxx_std_17)
target_include_directories(_tensilelite_gsu PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/../../../include")

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR OR ROCISA_STANDALONE)
    install(TARGETS _tensilelite_gsu DESTINATION .)
else()
    install(TARGETS _tensilelite_gsu DESTINATION "${CMAKE_INSTALL_LIBDIR}/hipblaslt"
        COMPONENT ${TENSILELITE_DEVEL_COMPONENT})
endif()
