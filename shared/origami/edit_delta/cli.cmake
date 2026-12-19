find_package(Python 3.9 REQUIRED COMPONENTS Interpreter Development.Module)
execute_process(COMMAND "${Python_EXECUTABLE}" -m nanobind --cmake_dir
                OUTPUT_VARIABLE _nanobind_dir OUTPUT_STRIP_TRAILING_WHITESPACE
                COMMAND_ERROR_IS_FATAL ANY)
find_package(nanobind CONFIG REQUIRED PATHS "${_nanobind_dir}")
nanobind_add_module(_origami_edit_delta edit_delta/bindings.cpp)
target_link_libraries(_origami_edit_delta PRIVATE roc::origami)
origami_add_version_resource(_origami_edit_delta "AMD Origami edit score adapter")
set(_edit_delta_hashes "")
foreach(_file IN ITEMS bindings.cpp cli.cmake edit_delta.cpp include/origami/edit_delta.hpp score.py.in)
    set(_source "${CMAKE_CURRENT_LIST_DIR}/${_file}")
    file(SHA256 "${_source}" _digest)
    string(APPEND _edit_delta_hashes "${_file}\t${_digest}\n")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${_source}")
endforeach()
string(SHA256 _edit_delta_hash "${_edit_delta_hashes}")
configure_file(edit_delta/score.py.in origami-score @ONLY
               FILE_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE
                                WORLD_READ WORLD_EXECUTE)
