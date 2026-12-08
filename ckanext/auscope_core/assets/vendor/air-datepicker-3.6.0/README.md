# Air Datepicker 3.6.0

The bundled JavaScript and CSS come from the [Air Datepicker 3.6.0 npm tarball](https://registry.npmjs.org/air-datepicker/-/air-datepicker-3.6.0.tgz).
The tarball SHA-512 is `fadc5492a6bde3dad70490e69100086ff19e859102258178ae6f57271558b445f6d82f56bc1a44fd7c02510641a29288929838c9c032489f651f724e83da904f`.
The [MIT licence from the upstream tag](https://github.com/t1m0n/air-datepicker/blob/v3.6.0/LICENSE.md)
is included here.

The JavaScript bundle has one local change immediately after its strict-mode
directive. A local Date constructor preserves Gregorian years 0001–0099 in
numeric constructor calls, which JavaScript otherwise interprets as 1901–1999.
The shim preserves native Date objects and uses a 400-year Gregorian cycle so
leap years and month rollover work. Reapply this change when updating the
bundle unless the upstream implementation already supports these years.
