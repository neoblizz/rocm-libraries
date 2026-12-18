find_package(Python 3.9 REQUIRED COMPONENTS Interpreter Development.Module)
execute_process(COMMAND "${Python_EXECUTABLE}" -m nanobind --cmake_dir
                OUTPUT_VARIABLE _nanobind_dir OUTPUT_STRIP_TRAILING_WHITESPACE
                COMMAND_ERROR_IS_FATAL ANY)
find_package(nanobind CONFIG REQUIRED PATHS "${_nanobind_dir}")
nanobind_add_module(_origami_edit_delta edit_delta/bindings.cpp)
target_link_libraries(_origami_edit_delta PRIVATE roc::origami)
origami_add_version_resource(_origami_edit_delta "AMD Origami edit score adapter")
configure_file(edit_delta/score.py.in origami-score @ONLY
               FILE_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE
                                WORLD_READ WORLD_EXECUTE)
