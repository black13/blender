/* SPDX-FileCopyrightText: 2026 Freestyle Probe Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup freestyle
 *
 * Toggleable, JSONL-based instrumentation primitive for the Freestyle
 * pipeline. All callers are expected to use the macro pattern:
 *
 *   FREESTYLE_LOG_BEGIN()
 *     Freestyle::Log::write("stage", "event", [&](auto &w) {
 *       w.key_uint("foo_id", id);
 *       ...
 *     });
 *   FREESTYLE_LOG_END()
 *
 * The macro expands to the call only when FREESTYLE_LOG_ENABLE is defined
 * at compile time AND FREESTYLE_LOG_DIR is set in the environment at run
 * time. When either gate is off, the call site is removed completely
 * (zero overhead, byte-identical object code).
 */

#pragma once

#ifdef FREESTYLE_LOG_ENABLE

#  include <cstdint>
#  include <functional>
#  include <string>

namespace Freestyle {
namespace Log {

/* Forward declaration; full definition lives in the .cpp. */
class JsonWriter;

/**
 * Initialize the logger. Reads FREESTYLE_LOG_DIR from the environment and
 * creates the directory if it does not exist. Idempotent. Returns true if
 * logging is active for the rest of the process.
 *
 * Safe to call multiple times; only the first call has effect.
 */
bool init();

/** Flush and close all stage streams. Safe to call when not initialized. */
void shutdown();

/**
 * Cheap accessor used by call sites to gate payload construction:
 *
 *   if (Freestyle::Log::enabled()) {
 *     Freestyle::Log::write("stage", "event", [&](auto &w) { ... });
 *   }
 *
 * Without the guard, the lambda is constructed even when disabled.
 */
bool enabled();

/**
 * Write one JSONL record to <log_dir>/<stage>.jsonl. The record is
 * serialized as: {"stage": "<stage>", "event": "<event>", ...payload}
 * followed by a newline.
 *
 * No-op when logging is disabled. The payload callback is only invoked
 * when logging is active.
 *
 * Stage names are lowercase, alphanumeric-with-underscores, and stable:
 *   "loader", "wxedge", "detector", "viewmap", "chain"
 *
 * Event names are stage-specific and follow the same convention.
 */
void write(const char *stage,
           const char *event,
           const std::function<void(JsonWriter &)> &payload);

/**
 * Write the run manifest as a single JSON object to <log_dir>/manifest.json.
 * Overwrites any existing file. Callers fill the payload with any keys
 * they want preserved for reproducibility (build flags, fixture path,
 * camera, etc).
 */
void writeManifest(const std::function<void(JsonWriter &)> &payload);

/**
 * Stable, monotonically increasing per-entity-kind ID. Each distinct
 * `entity_kind` string has its own counter starting at 1.
 *
 * Caller is responsible for caching the returned ID and re-using it
 * across stages when logging the same logical entity.
 */
uint32_t newId(const char *entity_kind);

/**
 * Minimal in-house JSON object builder. Field order is preserved as the
 * caller writes them. Strings are escaped per RFC 8259. Arrays are
 * supported via begin_array/end_array; arrays may not be nested for now
 * (sufficient for current pipeline payloads).
 *
 * Numbers: doubles are written with up to 17 significant digits to
 * round-trip exactly; integers print without decimal point.
 *
 * The class holds a reference to a caller-owned std::string buffer and
 * appends to it; it does not allocate beyond what std::string does.
 */
class JsonWriter {
 public:
  explicit JsonWriter(std::string &buf);

  /* Scalar fields. */
  void key_string(const char *key, const char *value);
  void key_string(const char *key, const std::string &value);
  void key_bool(const char *key, bool value);
  void key_int(const char *key, int64_t value);
  void key_uint(const char *key, uint64_t value);
  void key_double(const char *key, double value);
  void key_null(const char *key);

  /* Fixed-size numeric array fields. n is the element count. */
  void key_double_array(const char *key, const double *values, size_t n);
  void key_float_array(const char *key, const float *values, size_t n);
  void key_int_array(const char *key, const int64_t *values, size_t n);
  void key_uint_array(const char *key, const uint32_t *values, size_t n);

  /* Variable-length array support. After begin_array, call elem_*
   * methods. Close with end_array. */
  void begin_array(const char *key);
  void elem_int(int64_t value);
  void elem_uint(uint64_t value);
  void elem_double(double value);
  void elem_string(const char *value);
  void elem_string(const std::string &value);
  void end_array();

  /* Escape hatch: append already-encoded JSON for a key (no validation). */
  void key_raw(const char *key, const char *json);

 private:
  std::string &buf_;
  bool need_comma_ = false;
  bool in_array_ = false;
  bool array_need_comma_ = false;

  void writeFieldComma();
  void writeArrayElemComma();
  void writeKey(const char *key);
  void appendEscapedString(const char *s, size_t len);
  void appendEscapedString(const char *s);
  void appendDouble(double v);
};

}  // namespace Log
}  // namespace Freestyle

#endif /* FREESTYLE_LOG_ENABLE */
