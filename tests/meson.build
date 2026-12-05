if get_option('tests').allowed()
  # Exercise the frontend helper without linking libpkgcore:
  # the test verifies process signal policy only.
  deferred_signals_test = executable(
    'deferred-signals-test',
    [
      'deferred_signals_test.cpp',
      '../src/deferred_signals.cpp',
    ],
    include_directories: include_directories('../src'),
  )

  test('deferred frontend signals', deferred_signals_test)

  python = find_program('python3', required: get_option('tests'))
  if python.found()
    test('package lifecycle', python,
      args: files('package_lifecycle.py') + [pkgadd_exe, pkgrm_exe,
             pkginfo_exe, pkgchk_exe],
      timeout: 120,
    )
  endif
endif
