project(
  'pkgutils',
  'cpp',
  version: '7.0.1',
  meson_version: '>=1.2.0',
  default_options: [
    'cpp_std=c++11',
    'warning_level=3',
    'b_ndebug=if-release',
  ],
)

prefix = get_option('prefix')
want_static = get_option('link_mode') == 'static'

libpkgcore_dep = dependency(
  'libpkgcore',
  version: ['>=8.0.0', '<9.0.0'],
  required: true,
  static: want_static,
  fallback: ['libpkgcore', 'libpkgcore_dep'],
)

libpkgaudit_dep = dependency(
  'libpkgaudit',
  version: ['>=2.0.0', '<3.0.0'],
  required: true,
  static: want_static,
  fallback: ['libpkgaudit', 'libpkgaudit_dep'],
)

pkg_meta = {
  'PACKAGE_NAME': meson.project_name(),
  'PACKAGE_VERSION': meson.project_version(),
  'PACKAGE_STRING': meson.project_name() + ' ' + meson.project_version(),
  'PACKAGE_BUGREPORT': 'https://github.com/zeppe-lin/pkgutils/issues',
  'PACKAGE_URL': 'https://github.com/zeppe-lin/pkgutils',
  'LIBPKGCORE_VERSION': libpkgcore_dep.version(),
  'LIBPKGAUDIT_VERSION': libpkgaudit_dep.version(),
}

install_paths = {
  'PREFIX': prefix,
  'SYSCONFDIR': prefix / get_option('sysconfdir'),
  'SHAREDSTATEDIR': prefix / get_option('sharedstatedir'),
  'BINDIR': prefix / get_option('bindir'),
  'SBINDIR': prefix / get_option('sbindir'),
}

subdir('src')
subdir('man')
subdir('completion')
subdir('vim')
subdir('tests')
