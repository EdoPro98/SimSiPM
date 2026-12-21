#!/usr/bin/env python
###################################################################
#  SiPM - Silicon Photomultipliers simulation toolkit. Developed for high energy physics and particle phisics simulations.
#
#      License: MIT
#      Author:  Edoardo Proserpio
#
####################################################################
from setuptools import Extension, setup
from glob import glob
from pybind11.setup_helpers import (
    Pybind11Extension,
    build_ext,
    ParallelCompile,
    naive_recompile,
)
import os
import platform
import sysconfig

# Get description from README.md
with open("README.md", encoding="utf-8") as f:
    LONG_DESCRIPTION = f.read()

# Setup parallel compilation
if os.environ.get("NPY_NUM_BUILD_JOBS"):
    ParallelCompile("NPY_NUM_BUILD_JOBS", needs_recompile=naive_recompile).install()
else:
    ParallelCompile(needs_recompile=naive_recompile).install()

# Default version
__version__ = "0.0.0"
for l in open("include/SiPM.h").readlines():
    if "SIPM_VERSION" in l.split():
        __version__ = l.split()[-1].strip('"')
        break



def target_is_x86():
    """True if the module is built for an x86 CPU (the AVX2 flags do not exist on ARM)."""
    archflags = os.environ.get("ARCHFLAGS", "")  # macOS: set when targeting a specific arch
    if "-arch" in archflags:
        return "x86_64" in archflags
    return platform.machine().lower() in ("x86_64", "amd64", "i386", "i686", "x86")


# Optimize for modern CPUs
extra_compile_args = [
    "-DNDEBUG",
    "-O3",
    "-ffast-math",
    "-funsafe-math-optimizations",
]
if target_is_x86():
    # AVX2 + FMA implementations of the random number generator and of the signal
    # (ARM builds use the portable scalar code)
    extra_compile_args += ["-mfma", "-mavx2"]

# Custom compile flags for Mac-OS
if platform.system() == "Darwin":
    # On MacOS
    extra_compile_args.append("-fno-aligned-allocation")

extra_link_args = []
setup_options = {}
mingw_for_msvc_python = False

# Windows is built with MinGW-w64, never with MSVC
if platform.system() == "Windows":
    # strict -std=c++17 hides M_PI
    extra_compile_args.append("-D_USE_MATH_DEFINES")
    # Link the GCC runtime into the module, so that it runs without the MinGW DLLs
    # (libstdc++, libgcc, libwinpthread) next to it or in PATH
    extra_link_args += [
        "-static-libgcc",
        "-static-libstdc++",
        "-Wl,-Bstatic,--whole-archive",
        "-lwinpthread",
        "-Wl,--no-whole-archive,-Bdynamic",
    ]
    # The Python from python.org builds with MSVC by default: use MinGW-w64 instead
    # (the MSYS2 Python already does)
    if sysconfig.get_platform().startswith("win"):
        setup_options["build_ext"] = {"compiler": "mingw32"}
        mingw_for_msvc_python = True

# Get files
sources = []
sources.extend(glob("src/*.cpp"))
sources.extend(glob("python/*.cpp"))
include_dirs = ["include/", "extern/"]


class get_pybind_include(object):
    """Helper class to determine the pybind11 include path
    The purpose of this class is to postpone importing pybind11
    until it is actually installed, so that the ``get_include()``
    method can be invoked."""

    def __init__(self, user=False):
        self.user = user

    def __str__(self):
        import pybind11

        return pybind11.get_include(self.user)


if mingw_for_msvc_python:
    # Pybind11Extension would add the MSVC flags (/std:c++latest, /EHsc, /bigobj) for this Python
    ext_modules = [
        Extension(
            "SiPM",
            sources=sorted(sources),
            include_dirs=include_dirs + [get_pybind_include(), get_pybind_include(user=True)],
            extra_compile_args=["-std=c++17", "-fvisibility=hidden"] + extra_compile_args,
            extra_link_args=extra_link_args,
            language="c++",
        ),
    ]
else:
    ext_modules = [
        Pybind11Extension(
            "SiPM",
            sources=sorted(sources),
            include_dirs=[
                include_dirs,
                get_pybind_include(),
                get_pybind_include(user=True),
            ],
            extra_compile_args=extra_compile_args,
            extra_link_args=extra_link_args,
            language="c++",
        ),
    ]


setup(
    name="SiPM",
    version=__version__,
    author="Edoardo Proserpio",
    author_email="edoardo.proserpio@gmail.com",
    maintainer="Edoardo Proserpio",
    maintainer_email="edoardo.proserpio@gmail.com",
    url="https://github.com/EdoPro98/SimSiPM",
    description="Library for Silicon Photomultipliers simulation.",
    long_description=LONG_DESCRIPTION,
    long_description_content_type="text/markdown",
    ext_modules=ext_modules,
    include_dirs=include_dirs,
    cmdclass={"build_ext": build_ext},
    options=setup_options,
    zip_safe=False,
    license="MIT",
    classifiers=[
        "Development Status :: 4 - Beta",
        "License :: OSI Approved :: MIT License",
        "Topic :: Scientific/Engineering :: Physics",
        "Programming Language :: Python :: 3",
        "Programming Language :: C++",
    ],
)
