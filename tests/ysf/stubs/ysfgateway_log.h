// SPDX-License-Identifier: GPL-3.0-or-later
// Stands in for YSFGateway's Log.h in the Wires-X oracle build (force-included with -DLOG_H, tools/test_ysf.py):
// the real header pulls in nlohmann/json for the MQTT side, which the oracle neither has nor uses.
#ifndef YSFGATEWAY_LOG_SHIM_H
#define YSFGATEWAY_LOG_SHIM_H
#define LogDebug(fmt, ...)   Log(1U, fmt, ##__VA_ARGS__)
#define LogMessage(fmt, ...) Log(2U, fmt, ##__VA_ARGS__)
#define LogInfo(fmt, ...)    Log(3U, fmt, ##__VA_ARGS__)
#define LogWarning(fmt, ...) Log(4U, fmt, ##__VA_ARGS__)
#define LogError(fmt, ...)   Log(5U, fmt, ##__VA_ARGS__)
#define LogFatal(fmt, ...)   Log(6U, fmt, ##__VA_ARGS__)
extern void Log(unsigned int level, const char* fmt, ...);
#endif
