#ifndef CTA_CONTROLLER_UTC_CLOCK_H_
#define CTA_CONTROLLER_UTC_CLOCK_H_

#include <atomic>
#include <cstdint>
#include <ctime>
#include <iosfwd>
#include <string>

struct CtaUtcTime
{
	std::uint32_t seconds;
	std::int8_t zoneQuarterHours;
	std::uint8_t dstQuarterHours;
	std::int64_t expirationUnix;
	std::int64_t remainingSeconds;
	std::string tableSource;
	bool expiringSoon() const { return remainingSeconds <= 30 * 86400; }
	std::string tableDetails() const;
};

// Only the service loop consumes requests. The interactive thread can arm one.
class SimpleTimeSyncSchedule
{
    bool automatic;
    std::atomic<bool> requested{false};
    std::time_t lastBoundary = -1;
public:
    explicit SimpleTimeSyncSchedule(bool enabled) : automatic(enabled) {}
    void request() { requested = true; }
    void unsupported() { automatic = false; }
    bool take(std::time_t now, std::tm& local, bool& manual);
};

bool synchronizedSystemTime(std::time_t& now, std::string& error);
bool encodeCtaUtcTime(std::time_t now, std::istream& leapTable, CtaUtcTime& result, std::string& error);
bool readSystemCtaUtcTime(CtaUtcTime& result, std::string& error);
bool selectCtaUtcTime(std::time_t now, std::istream& local, std::istream& system,
                      CtaUtcTime& result, std::string& error);

#endif
