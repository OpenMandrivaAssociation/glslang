# SONAME tracks the upstream major parsed from CHANGES.md. 16.6.0 stays 16.
%define major 16
%define libname %mklibname %{name}
%define devname %mklibname %{name} -d

# Cyclic dependencies between HLSL and glslang, we can't build with --no-undefined
# for the time being: https://github.com/KhronosGroup/glslang/issues/1484
%define _disable_ld_no_undefined 1

# (tpg) reduce the debug
%global optflags %{optflags} -g1

Name:		glslang
Version:	16.6.0
Release:	1
Summary:	Khronos reference front-end for GLSL and ESSL, and sample SPIR-V generator
Group:		System/Libraries
License:	BSD and GPLv3+ and ASL 2.0
URL:		https://github.com/KhronosGroup/glslang
Source0:	%url/archive/%{version}/%{name}-%{version}.tar.gz
# Shared system SPIRV-Tools for the C API. The static optimizer stays
# private so libglslang does not export a second copy of that ABI.
Patch0:		glslang-system-spirv-tools.patch
# https://github.com/KhronosGroup/glslang/pull/1621
# Historical pkg-config patch. 16.x uses find_package, and this does not apply.
#Patch1:		0001-CMake-Allow-linking-against-system-installed-SPIRV-T.patch
# https://github.com/KhronosGroup/glslang/pull/2419
#Patch2:		0001-CMake-Make-glslang-default-resource-limits-STATIC.patch
#Patch3:		0002-CMake-Use-VERSION-SOVERSION-for-all-shared-libs.patch
BuildRequires:	cmake
BuildRequires:	ninja
BuildRequires:	python
BuildRequires:	cmake(SPIRV-Tools)
BuildRequires:	cmake(SPIRV-Tools-opt)

%description
%{name} is the official reference compiler front end for the OpenGL
ES and OpenGL shading languages. It implements a strict
interpretation of the specifications for these languages.

%package -n %{libname}
Summary:	Library files for %{name}
Group:		System/Libraries
%rename %mklibname glslang 11

%description -n %{libname}
Library files for %{name}.

%package -n %{devname}
Summary:	Development files for %{name}
Group:		Development/Other
Requires:	%{libname} = %{EVRD}
Provides:	%{name}-devel = %{EVRD}

%description -n %{devname}
%{name} is the official reference compiler front end for the OpenGL
ES and OpenGL shading languages. It implements a strict
interpretation of the specifications for these languages.

%prep
%autosetup -p1

# Fix rpmlint warning on debuginfo
find . -name '*.h' -or -name '*.cpp' -or -name '*.hpp'| xargs chmod a-x

%build
# ALLOW_EXTERNAL_SPIRV_TOOLS uses the system SPIRV-Tools that matches
# known_good.json for this release (v2026.4, ef96ed76). The bash
# testsuite runs in %%check; gtest is not required for that.
%cmake \
	-DALLOW_EXTERNAL_SPIRV_TOOLS:BOOL=ON \
	-DGLSLANG_TESTS:BOOL=OFF \
	-G Ninja

%ninja_build

%install
%ninja_install -C build

# For compatibility with old versions
ln -s %{name}/SPIRV %{buildroot}%{_includedir}/

# Not needed, linked into the shared libs
rm -f %{buildroot}%{_libdir}/*.a

# -lglslang must also pull in the shared C API. The versioned library
# keeps the optimizer private and records DT_NEEDED on
# libSPIRV-Tools-shared, which is enough for programs already built.
# AS_NEEDED drops the extra dependency when the program does not
# reference those symbols.
rm -f %{buildroot}%{_libdir}/libglslang.so
cat > %{buildroot}%{_libdir}/libglslang.so << 'EOF'
INPUT(libglslang.so.%{major} AS_NEEDED(-lSPIRV-Tools-shared))
EOF

so=%{buildroot}%{_libdir}/libglslang.so.%{major}
if nm -D --defined-only "$so" | grep -E ' spv'; then
	echo "libglslang exports SPIRV-Tools symbols" >&2
	exit 1
fi
# Options objects must stay in libSPIRV-Tools-shared. A local copy is the
# old duplicated ABI (spvOptimizerOptionsCreate must be undefined here).
if nm "$so" | grep -E ' [tT] spvOptimizerOptionsCreate$'; then
	echo "libglslang embedded spvOptimizerOptionsCreate" >&2
	exit 1
fi
if ! nm -D --undefined-only "$so" | grep -q ' spvOptimizerOptionsCreate$'; then
	echo "libglslang does not use the system spvOptimizerOptionsCreate" >&2
	exit 1
fi
if ! readelf -d "$so" | grep -q 'libSPIRV-Tools-shared\.so'; then
	echo "libglslang does not need libSPIRV-Tools-shared" >&2
	exit 1
fi
if ! nm -D --defined-only "$so" | grep -q glslang; then
	echo "libglslang exports no glslang symbols" >&2
	exit 1
fi

%check
# spirv-remap is gone. runtests takes the glslang binary and an HLSL flag.
cd Test
LD_LIBRARY_PATH="%{buildroot}%{_libdir}${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" ./runtests localResults %{buildroot}%{_bindir}/glslang 1
cd -

%files
%doc README.md
%{_bindir}/glslang
%{_bindir}/glslangValidator

%files -n %{libname}
%{_libdir}/lib%{name}*.so.%{major}*
%{_libdir}/libSPIRV.so.%{major}*

%files -n %{devname}
%{_includedir}/SPIRV
%{_includedir}/%{name}/
%{_libdir}/lib%{name}*.so
%{_libdir}/libSPIRV.so
%{_libdir}/cmake/glslang
#{_libdir}/cmake/*.cmake
