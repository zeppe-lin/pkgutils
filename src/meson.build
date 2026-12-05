conf = configuration_data()

foreach k, v: pkg_meta + install_paths
  conf.set_quoted(k, v)
endforeach

configure_file(
  output: 'pkgutils-config.h',
  configuration: conf,
)

internal_inc = include_directories('.')

# Signal policy belongs to the mutating command frontends, not
# libpkgcore and not the read-only pkginfo/pkgchk consumers.
mutation_frontend_sources = ['deferred_signals.cpp']

common_sources = ['version.cpp']
common_deps = [libpkgcore_dep, libpkgaudit_dep]
common_incs = [internal_inc]
common_link_args = []

if want_static
  common_link_args += ['-static']
endif

exe_kwargs = {
  'dependencies': common_deps,
  'include_directories': common_incs,
  'link_args': common_link_args,
  'pie': not want_static,
  'install': true,
}

pkgadd_exe = executable(
  'pkgadd',
  ['pkgadd.cpp'] + common_sources + mutation_frontend_sources,
  kwargs: exe_kwargs,
  install_dir: install_paths['SBINDIR'],
)

pkgrm_exe = executable(
  'pkgrm',
  ['pkgrm.cpp'] + common_sources + mutation_frontend_sources,
  kwargs: exe_kwargs,
  install_dir: install_paths['SBINDIR'],
)

pkgchk_exe = executable(
  'pkgchk',
  ['pkgchk.cpp'] + common_sources,
  kwargs: exe_kwargs,
  install_dir: install_paths['BINDIR'],
)

pkginfo_exe = executable(
  'pkginfo',
  ['pkginfo.cpp'] + common_sources,
  kwargs: exe_kwargs,
  install_dir: install_paths['BINDIR'],
)
