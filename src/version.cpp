/*!
 * \file  version.cpp
 * \brief Implementation of shared version reporting for pkgutils.
 *
 * \copyright See COPYING for license terms and COPYRIGHT for notices.
 */

#include <iostream>

#include <libpkgcore/pkgutil.h>

#include "pkgutils-config.h"
#include "version.h"

namespace pkgutils {

void
print_version(const char* progname)
{
  std::cout << progname << " (" << PACKAGE_NAME << ") "
            << PACKAGE_VERSION << '\n';

  std::cout << "using libpkgcore " << LIBPKGCORE_VERSION;

  const unsigned int feats = pkgcore_features();
  if (feats != PKGCORE_FEAT_NONE) {
    std::cout << " (";
    bool first = true;

    if (feats & PKGCORE_FEAT_ACL) {
      std::cout << "acl";
      first = false;
    }

    if (feats & PKGCORE_FEAT_XATTR) {
      if (!first)
        std::cout << ' ';
      std::cout << "xattr";
    }

    std::cout << ')';
  }
  std::cout << '\n';

#ifdef LIBPKGAUDIT_VERSION
  std::cout << "using libpkgaudit " << LIBPKGAUDIT_VERSION << '\n';
#endif
}

} // namespace pkgutils
