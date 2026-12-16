cmake_minimum_required(VERSION 3.12)
set(CMAKE_CXX_FLAGS_INIT -ffast-math)
project(SimSiPM VERSION 1 DESCRIPTION "Library for SiPM simulation" LANGUAGES CXX)
include(GNUInstallDirs)
include(CMakePackageConfigHelpers)
include(CMakeDependentOption)
include(FeatureSummary)

if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE "Release" CACHE STRING
    "Choose the type of build, options are: Debug Release RelWithDebInfo MinSizeRel."
    FORCE)
endif(NOT CMAKE_BUILD_TYPE)

set(SIPM_BUILD_PYTHON OFF CACHE BOOL "Compile python bindings for SiPM simulation library")
set(SIPM_ENABLE_TEST OFF CACHE BOOL "Build tests for SiPM simulation library")
set(SIPM_ENABLE_BENCH OFF CACHE BOOL "Build benchmarks for SiPM simulation library")
set(SIPM_BUILD_DOCS OFF CACHE BOOL "Build documentation for SiPM simulation library")
set(SIPM_BUILD_GUI OFF CACHE BOOL "Build the interactive GUI example (fetches GLFW, Dear ImGui, ImPlot)")
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(WIN32)
  # M_PI and friends are hidden by strict -std=c++17 on MinGW
  add_compile_definitions(_USE_MATH_DEFINES)
endif()

# nlohmann/json — try system install first, then fetch single-header release
find_package(nlohmann_json 3.2.0 QUIET)
if(NOT nlohmann_json_FOUND)
  message(STATUS "nlohmann_json not found on system — fetching from GitHub")
  include(FetchContent)
  FetchContent_Declare(
    nlohmann_json
    GIT_REPOSITORY https://github.com/nlohmann/json.git
    GIT_TAG        v3.11.3
    GIT_SHALLOW    TRUE
  )
  set(JSON_BuildTests OFF CACHE INTERNAL "")
  set(JSON_Install    OFF CACHE INTERNAL "")
  FetchContent_MakeAvailable(nlohmann_json)
endif()

if (CMAKE_PROJECT_NAME STREQUAL PROJECT_NAME)
	if(SIPM_ENABLE_TEST)
	    enable_testing() # so that ctest also works from the top-level build directory
	    add_subdirectory(tests)
	endif(SIPM_ENABLE_TEST)
endif ()

if (CMAKE_PROJECT_NAME STREQUAL PROJECT_NAME)
  if(SIPM_ENABLE_BENCH)
	    add_subdirectory(bench)
    endif(SIPM_ENABLE_BENCH)
endif ()

if(SIPM_BUILD_DOCS)
  add_subdirectory(docs)
endif()


# Get files
file(GLOB_RECURSE src "src/*.cpp")
file(GLOB_RECURSE include "include/*.h")
file(GLOB_RECURSE pysrc "python/*.cpp")

# Library
add_library(sipm SHARED
  ${src}
  ${include}
)

# Include files
target_include_directories(sipm PUBLIC
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}>
    $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}/sipm>
)

target_link_libraries(sipm PRIVATE nlohmann_json::nlohmann_json)
set_target_properties(sipm PROPERTIES VERSION 1 OUTPUT_NAME sipm)
set_property(TARGET sipm PROPERTY PUBLIC_HEADER ${include})

if(SIPM_BUILD_GUI)
  add_subdirectory(examples/gui)
endif()

feature_summary(WHAT ALL)

# Install
install(TARGETS sipm EXPORT sipm-config
	LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR}
	ARCHIVE DESTINATION ${CMAKE_INSTALL_LIBDIR}
	RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR}  # the .dll on Windows, nothing on other platforms
	PUBLIC_HEADER DESTINATION ${CMAKE_INSTALL_INCLUDEDIR}/sipm
)

install(EXPORT sipm-config
	FILE sipm-config.cmake
	DESTINATION "${CMAKE_INSTALL_DATADIR}/sipm/cmake"
	NAMESPACE sipm::
)

if (SIPM_BUILD_PYTHON)
	set(PYBIND11_FINDPYTHON ON)
	find_package(pybind11 CONFIG REQUIRED)
	pybind11_add_module(SiPM MODULE ${pysrc} ${src} ${include})
	target_include_directories(SiPM PRIVATE 
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
	)
	set_property(TARGET SiPM PROPERTY CXX_STANDARD 17)
  	target_compile_options(SiPM PRIVATE -fvisibility=hidden -ffast-math -O3)
	target_link_libraries(SiPM PRIVATE nlohmann_json::nlohmann_json)

	install(TARGETS SiPM
	LIBRARY DESTINATION lib/python${Python_VERSION_MAJOR}.${Python_VERSION_MINOR}/site-packages
	)
endif (SIPM_BUILD_PYTHON)
