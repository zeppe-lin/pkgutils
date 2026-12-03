/*!
 * \file  version.h
 * \brief Shared version and capability reporting for pkgutils frontends.
 *
 * \copyright See COPYING for license terms and COPYRIGHT for notices.
 */

#pragma once

namespace pkgutils {

/*!
 * \brief Prints utility version, library versions, and active
 *        libpkgcore feature flags to standard output.
 * \param progname Invoked utility name (e.g., "pkgadd", "pkgchk").
 */
void print_version(const char* progname);

} // namespace pkgutils
