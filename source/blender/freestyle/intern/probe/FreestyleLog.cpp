/* SPDX-FileCopyrightText: 2026 Freestyle Probe Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup freestyle
 *
 * Implementation of the toggleable JSONL logger. See FreestyleLog.h.
 */

#include "FreestyleLog.h"

#ifdef FREESTYLE_LOG_ENABLE

#  include <atomic>
#  include <cmath>
#  include <cstdio>
#  include <cstdlib>
#  include <cstring>
#  include <filesystem>
#  include <fstream>
#  include <map>
#  include <mutex>
#  include <string>
#  include <unordered_map>

namespace Freestyle {
namespace Log {

namespace {

std::atomic<bool> g_enabled{false};
std::atomic<bool> g_initialized{false};
std::filesystem::path g_dir;

/* Per-stage open streams. The map is keyed by stage name. The mutex
 * guards both the map and writes to any contained stream — Freestyle
 * pipeline runs single-threaded for a given scene during the probe runs,
 * so this is the simple-and-correct option. */
std::map<std::string, std::ofstream> g_streams;
std::mutex g_streams_mutex;

/* Per-entity-kind monotonic counters. */
std::unordered_map<std::string, uint32_t> g_id_counters;
std::mutex g_id_mutex;

}  // namespace

bool init()
{
  bool already = g_initialized.exchange(true, std::memory_order_acq_rel);
  if (already) {
    return g_enabled.load(std::memory_order_relaxed);
  }

  const char *dir = std::getenv("FREESTYLE_LOG_DIR");
  if (dir == nullptr || dir[0] == '\0') {
    g_enabled.store(false, std::memory_order_release);
    return false;
  }

  std::error_code ec;
  std::filesystem::create_directories(dir, ec);
  if (ec) {
    /* Cannot create or access the log directory: stay disabled. */
    g_enabled.store(false, std::memory_order_release);
    return false;
  }

  g_dir = dir;
  g_enabled.store(true, std::memory_order_release);
  return true;
}

void shutdown()
{
  std::lock_guard<std::mutex> lk(g_streams_mutex);
  for (auto &entry : g_streams) {
    entry.second.flush();
    entry.second.close();
  }
  g_streams.clear();
  g_enabled.store(false, std::memory_order_release);
  g_initialized.store(false, std::memory_order_release);
}

bool enabled()
{
  /* Lazy init: when FreestyleLog is linked into bf_freestyle, there is no
   * single Blender startup hook that calls Log::init() up front. The probe
   * does call init() explicitly, but a full Blender render reaches Log::write
   * without one. Lazy-initialize here so the first call to enabled() (or the
   * first call to write() which calls enabled()) reads FREESTYLE_LOG_DIR and
   * sets up the streams.
   *
   * Freestyle's pipeline runs single-threaded per scene during a render, so
   * a relaxed flag check before init() is sufficient. */
  if (!g_initialized.load(std::memory_order_acquire)) {
    init();
  }
  return g_enabled.load(std::memory_order_relaxed);
}

void write(const char *stage,
           const char *event,
           const std::function<void(JsonWriter &)> &payload)
{
  if (!enabled()) {
    return;
  }

  std::string buf;
  buf.reserve(256);
  buf += '{';
  JsonWriter writer(buf);
  writer.key_string("stage", stage);
  writer.key_string("event", event);
  if (payload) {
    payload(writer);
  }
  buf += "}\n";

  std::lock_guard<std::mutex> lk(g_streams_mutex);
  auto it = g_streams.find(stage);
  if (it == g_streams.end()) {
    auto path = g_dir / (std::string(stage) + ".jsonl");
    std::ofstream stream(path, std::ios::out | std::ios::trunc);
    if (!stream) {
      return;
    }
    auto inserted = g_streams.emplace(std::string(stage), std::move(stream));
    it = inserted.first;
  }
  it->second.write(buf.data(), static_cast<std::streamsize>(buf.size()));
}

void writeManifest(const std::function<void(JsonWriter &)> &payload)
{
  if (!enabled()) {
    return;
  }
  auto path = g_dir / "manifest.json";
  std::ofstream stream(path, std::ios::out | std::ios::trunc);
  if (!stream) {
    return;
  }
  std::string buf;
  buf.reserve(256);
  buf += '{';
  JsonWriter writer(buf);
  if (payload) {
    payload(writer);
  }
  buf += "}\n";
  stream.write(buf.data(), static_cast<std::streamsize>(buf.size()));
}

uint32_t newId(const char *entity_kind)
{
  std::lock_guard<std::mutex> lk(g_id_mutex);
  uint32_t &counter = g_id_counters[std::string(entity_kind)];
  return ++counter;
}

/* ---------------------------------------------------------------- */
/* JsonWriter                                                       */
/* ---------------------------------------------------------------- */

JsonWriter::JsonWriter(std::string &buf) : buf_(buf) {}

void JsonWriter::writeFieldComma()
{
  if (in_array_) {
    /* Misuse: writing a key inside an open array. The end_array() call
     * is the caller's responsibility. We still produce well-formed JSON
     * by closing the array first. */
    end_array();
  }
  if (need_comma_) {
    buf_ += ',';
  }
  need_comma_ = true;
}

void JsonWriter::writeArrayElemComma()
{
  if (array_need_comma_) {
    buf_ += ',';
  }
  array_need_comma_ = true;
}

void JsonWriter::writeKey(const char *key)
{
  writeFieldComma();
  buf_ += '"';
  appendEscapedString(key);
  buf_ += "\":";
}

void JsonWriter::appendEscapedString(const char *s)
{
  appendEscapedString(s, std::strlen(s));
}

void JsonWriter::appendEscapedString(const char *s, size_t len)
{
  for (size_t i = 0; i < len; ++i) {
    unsigned char c = static_cast<unsigned char>(s[i]);
    switch (c) {
      case '"':
        buf_ += "\\\"";
        break;
      case '\\':
        buf_ += "\\\\";
        break;
      case '\n':
        buf_ += "\\n";
        break;
      case '\r':
        buf_ += "\\r";
        break;
      case '\t':
        buf_ += "\\t";
        break;
      case '\b':
        buf_ += "\\b";
        break;
      case '\f':
        buf_ += "\\f";
        break;
      default:
        if (c < 0x20) {
          char tmp[8];
          std::snprintf(tmp, sizeof(tmp), "\\u%04x", c);
          buf_ += tmp;
        }
        else {
          buf_ += static_cast<char>(c);
        }
    }
  }
}

void JsonWriter::appendDouble(double v)
{
  /* 17 significant digits for round-trip on IEEE-754 binary64. */
  char tmp[40];
  if (std::isnan(v) || std::isinf(v)) {
    /* JSON has no NaN/Inf. Emit null and let the consumer flag it. */
    buf_ += "null";
    return;
  }
  int n = std::snprintf(tmp, sizeof(tmp), "%.17g", v);
  if (n > 0 && static_cast<size_t>(n) < sizeof(tmp)) {
    buf_.append(tmp, static_cast<size_t>(n));
  }
  else {
    buf_ += "null";
  }
}

void JsonWriter::key_string(const char *key, const char *value)
{
  writeKey(key);
  buf_ += '"';
  if (value != nullptr) {
    appendEscapedString(value);
  }
  buf_ += '"';
}

void JsonWriter::key_string(const char *key, const std::string &value)
{
  writeKey(key);
  buf_ += '"';
  appendEscapedString(value.data(), value.size());
  buf_ += '"';
}

void JsonWriter::key_bool(const char *key, bool value)
{
  writeKey(key);
  buf_ += value ? "true" : "false";
}

void JsonWriter::key_int(const char *key, int64_t value)
{
  writeKey(key);
  char tmp[32];
  int n = std::snprintf(tmp, sizeof(tmp), "%lld", static_cast<long long>(value));
  if (n > 0) {
    buf_.append(tmp, static_cast<size_t>(n));
  }
}

void JsonWriter::key_uint(const char *key, uint64_t value)
{
  writeKey(key);
  char tmp[32];
  int n = std::snprintf(tmp, sizeof(tmp), "%llu", static_cast<unsigned long long>(value));
  if (n > 0) {
    buf_.append(tmp, static_cast<size_t>(n));
  }
}

void JsonWriter::key_double(const char *key, double value)
{
  writeKey(key);
  appendDouble(value);
}

void JsonWriter::key_null(const char *key)
{
  writeKey(key);
  buf_ += "null";
}

void JsonWriter::key_double_array(const char *key, const double *values, size_t n)
{
  writeKey(key);
  buf_ += '[';
  for (size_t i = 0; i < n; ++i) {
    if (i != 0) {
      buf_ += ',';
    }
    appendDouble(values[i]);
  }
  buf_ += ']';
}

void JsonWriter::key_float_array(const char *key, const float *values, size_t n)
{
  writeKey(key);
  buf_ += '[';
  for (size_t i = 0; i < n; ++i) {
    if (i != 0) {
      buf_ += ',';
    }
    appendDouble(static_cast<double>(values[i]));
  }
  buf_ += ']';
}

void JsonWriter::key_int_array(const char *key, const int64_t *values, size_t n)
{
  writeKey(key);
  buf_ += '[';
  for (size_t i = 0; i < n; ++i) {
    if (i != 0) {
      buf_ += ',';
    }
    char tmp[32];
    int written = std::snprintf(tmp, sizeof(tmp), "%lld", static_cast<long long>(values[i]));
    if (written > 0) {
      buf_.append(tmp, static_cast<size_t>(written));
    }
  }
  buf_ += ']';
}

void JsonWriter::key_uint_array(const char *key, const uint32_t *values, size_t n)
{
  writeKey(key);
  buf_ += '[';
  for (size_t i = 0; i < n; ++i) {
    if (i != 0) {
      buf_ += ',';
    }
    char tmp[16];
    int written = std::snprintf(tmp, sizeof(tmp), "%u", values[i]);
    if (written > 0) {
      buf_.append(tmp, static_cast<size_t>(written));
    }
  }
  buf_ += ']';
}

void JsonWriter::begin_array(const char *key)
{
  writeKey(key);
  buf_ += '[';
  in_array_ = true;
  array_need_comma_ = false;
}

void JsonWriter::end_array()
{
  if (!in_array_) {
    return;
  }
  buf_ += ']';
  in_array_ = false;
  array_need_comma_ = false;
}

void JsonWriter::elem_int(int64_t value)
{
  if (!in_array_) {
    return;
  }
  writeArrayElemComma();
  char tmp[32];
  int n = std::snprintf(tmp, sizeof(tmp), "%lld", static_cast<long long>(value));
  if (n > 0) {
    buf_.append(tmp, static_cast<size_t>(n));
  }
}

void JsonWriter::elem_uint(uint64_t value)
{
  if (!in_array_) {
    return;
  }
  writeArrayElemComma();
  char tmp[32];
  int n = std::snprintf(tmp, sizeof(tmp), "%llu", static_cast<unsigned long long>(value));
  if (n > 0) {
    buf_.append(tmp, static_cast<size_t>(n));
  }
}

void JsonWriter::elem_double(double value)
{
  if (!in_array_) {
    return;
  }
  writeArrayElemComma();
  appendDouble(value);
}

void JsonWriter::elem_string(const char *value)
{
  if (!in_array_) {
    return;
  }
  writeArrayElemComma();
  buf_ += '"';
  if (value != nullptr) {
    appendEscapedString(value);
  }
  buf_ += '"';
}

void JsonWriter::elem_string(const std::string &value)
{
  if (!in_array_) {
    return;
  }
  writeArrayElemComma();
  buf_ += '"';
  appendEscapedString(value.data(), value.size());
  buf_ += '"';
}

void JsonWriter::key_raw(const char *key, const char *json)
{
  writeKey(key);
  if (json != nullptr) {
    buf_.append(json);
  }
  else {
    buf_ += "null";
  }
}

}  // namespace Log
}  // namespace Freestyle

#endif /* FREESTYLE_LOG_ENABLE */
