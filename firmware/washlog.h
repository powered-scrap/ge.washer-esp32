// washlog.h - on-board wash history + recent event log + the /washer web page (no other computer needed).
// History: last N washes in flash (ESPHome preferences / NVS), survives restarts.
// Events: last EV_N in RAM (lost on restart).  Page: GET /washer   data: GET /washer/data.json
#pragma once
#include "esphome.h"
#include "esphome/components/web_server_base/web_server_base.h"
#include "washer_ui.h"
#include <cstdarg>
#include <string>

namespace wl {

static const int N = 40;        // washes kept
static const int EV_N = 150;    // events kept in RAM
enum Outcome : uint8_t { RUNNING = 0, COMPLETED = 1, STOPPED = 2, FAULTED = 3, INTERRUPTED = 4 };

struct WashRec {
  uint32_t start, end;          // unix time (0 = clock not set yet)
  uint32_t up_start;            // uptime ms at start (fallback ordering)
  uint16_t st[12];              // net seconds per step (0 = not run); pauses excluded
  uint16_t fill[3];             // seconds to "full": wash fill, rinse fill, rinse-2 fill
  uint16_t reset[3];            // drain seconds until "not full": drains at steps 2, 6, 10
  uint16_t pause_s;             // total paused seconds
  uint16_t pump_s;              // total seconds the pump ran
  uint8_t prog;                 // 0 custom (GUI times), 1 rinse only, 2 spin only, 3 heavy duty, 4 normal
  uint8_t wtemp, rtemp, stemp;  // 0 hot 1 warm 2 cold
  uint8_t load;                 // 0 small 1 medium 2 large
  uint8_t outcome;
  uint8_t last_step;
  uint8_t pad[3];
};
struct Ring {
  uint32_t magic;
  uint16_t head;   // index of the newest record
  uint16_t count;
  WashRec r[N];
};
struct Ev {
  uint32_t t;      // unix time, or uptime seconds | 0x80000000 if clock not set
  char s[60];
};

static Ring ring;
static Ev evs[EV_N];
static int ev_head = -1, ev_count = 0;
static ESPPreferenceObject pref;
static bool active = false;     // a wash record is open
static const uint32_t MAGIC = 0x57415349;  // bumped when WashRec changes (old history is then cleared)
static uint32_t pump_ms = 0;

inline uint32_t now_epoch() {
  auto t = id(sntp_time).now();
  return t.is_valid() ? (uint32_t) t.timestamp : 0;
}

inline void ev(const char *fmt, ...) {
  ev_head = (ev_head + 1) % EV_N;
  if (ev_count < EV_N) ev_count++;
  uint32_t e = now_epoch();
  evs[ev_head].t = e ? e : (0x80000000u | (millis() / 1000));
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(evs[ev_head].s, sizeof(evs[ev_head].s), fmt, ap);
  va_end(ap);
}

inline void save(bool sync = false) {
  pref.save(&ring);
  if (sync) global_preferences->sync();
}
inline WashRec &cur() { return ring.r[ring.head]; }

inline void begin(uint8_t prog, uint8_t wt, uint8_t rt, uint8_t stt, uint8_t load) {
  if (ring.count) ring.head = (ring.head + 1) % N;
  if (ring.count < N) ring.count++;
  WashRec &w = cur();
  memset(&w, 0, sizeof(w));
  w.start = now_epoch(); w.up_start = millis(); w.prog = prog; w.wtemp = wt; w.rtemp = rt; w.stemp = stt; w.load = load;
  w.outcome = RUNNING;
  active = true; pump_ms = 0;
  save(true);
}
inline void pump(uint32_t dt_ms) { if (active) pump_ms += dt_ms; }
inline void stage(int idx, uint32_t secs) {
  if (!active || idx < 0 || idx > 11) return;
  cur().st[idx] = secs > 65535 ? 65535 : secs; cur().last_step = idx; cur().pump_s = pump_ms / 1000; save();
}
inline void fill(int idx, uint32_t secs) {
  if (!active) return;
  int k = idx == 0 ? 0 : (idx == 4 ? 1 : (idx == 8 ? 2 : -1));
  if (k >= 0) { cur().fill[k] = secs; save(); }
}
inline void reset(int idx, uint32_t secs) {
  if (!active) return;
  int k = idx == 2 ? 0 : (idx == 6 ? 1 : (idx == 10 ? 2 : -1));
  if (k >= 0) cur().reset[k] = secs;
}
inline void paused(uint32_t secs) { if (active) cur().pause_s += secs; }
inline void end(uint8_t outcome) {
  if (!active) return;
  cur().outcome = outcome; cur().end = now_epoch(); cur().pump_s = pump_ms / 1000; active = false; save(true);
}

class Handler : public AsyncWebHandler {
 public:
  bool canHandle(AsyncWebServerRequest *request) const override {
    char buf[AsyncWebServerRequest::URL_BUF_SIZE];
    StringRef u = request->url_to(buf);
    return request->method() == HTTP_GET && (u == "/washer" || u == "/washer/" || u == "/washer/data.json");
  }
  void handleRequest(AsyncWebServerRequest *request) override {
    char buf[AsyncWebServerRequest::URL_BUF_SIZE];
    StringRef u = request->url_to(buf);
    if (u == "/washer/data.json") {
      std::string j;
      j.reserve(9000);
      char t[200];
      snprintf(t, sizeof(t), "{\"now\":%u,\"up\":%u,\"active\":%d,\"washes\":[", (unsigned) now_epoch(), (unsigned) (millis() / 1000), active ? 1 : 0);
      j += t;
      for (int i = 0; i < ring.count; i++) {
        const WashRec &w = ring.r[(ring.head - i + N) % N];
        if (i) j += ",";
        snprintf(t, sizeof(t), "{\"start\":%u,\"end\":%u,\"prog\":%u,\"wt\":%u,\"rt\":%u,\"spt\":%u,\"load\":%u,\"out\":%u,\"pause\":%u,\"pump\":%u,\"last\":%u,\"st\":[",
                 (unsigned) w.start, (unsigned) w.end, w.prog, w.wtemp, w.rtemp, w.stemp, w.load, w.outcome, w.pause_s, w.pump_s, w.last_step);
        j += t;
        for (int k = 0; k < 12; k++) { snprintf(t, sizeof(t), k ? ",%u" : "%u", w.st[k]); j += t; }
        snprintf(t, sizeof(t), "],\"fill\":[%u,%u,%u],\"reset\":[%u,%u,%u]}", w.fill[0], w.fill[1], w.fill[2], w.reset[0], w.reset[1], w.reset[2]);
        j += t;
      }
      j += "],\"events\":[";
      for (int i = 0; i < ev_count; i++) {
        const Ev &e = evs[(ev_head - i + EV_N) % EV_N];
        if (i) j += ",";
        snprintf(t, sizeof(t), "[%u,\"", (unsigned) e.t);
        j += t;
        for (const char *c = e.s; *c; c++) { if (*c == '"' || *c == '\\') j += '\\'; j += *c; }
        j += "\"]";
      }
      j += "]}";
      auto *res = request->beginResponse(200, "application/json", j);
      res->addHeader("Cache-Control", "no-store");
      request->send(res);   // the request owns and frees the response
      return;
    }
    auto *res = request->beginResponse(200, "text/html", WASHER_UI_GZ, sizeof(WASHER_UI_GZ));
    res->addHeader("Content-Encoding", "gzip");
    res->addHeader("Cache-Control", "no-store");
    request->send(res);
  }
};

inline void setup() {
  pref = global_preferences->make_preference<Ring>(0x7A5A0001u, true);
  if (!pref.load(&ring) || ring.magic != MAGIC) {
    memset(&ring, 0, sizeof(ring));
    ring.magic = MAGIC;
  }
  if (ring.count && cur().outcome == RUNNING) { cur().outcome = INTERRUPTED; save(true); }   // board restarted mid-wash
  ev("board started (%u washes in history)", ring.count);
  web_server_base::global_web_server_base->add_handler(new Handler());
}

}  // namespace wl
