#pragma once

#include "json_util.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <ctime>
#include <fstream>
#include <iomanip>
#include <map>
#include <mutex>
#include <random>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace gm {

constexpr int64_t DAY_MS = 86400000LL;
constexpr int64_t MIN_MS = 60000LL;

struct Country {
    std::string code;
    std::string num;
    std::string name;
    std::string capital;
    std::string region;
    double lon = 0.0;
    double lat = 0.0;
    bool small = false;
    std::vector<std::string> altNames;
    std::vector<std::string> altCapitals;
};

struct Card {
    std::string state = "new"; // "new", "learning", "review"
    int reps = 0;
    int interval = 0;
    double ease = 2.5;
    int lapses = 0;
    int64_t due = 0;
    int64_t lastReview = 0;
};

struct Settings {
    bool voice = false;
    bool voiceSetByUser = false;
    int dailyNewLimit = 20;
    std::map<std::string, int> deckLimits = {{"capital", 20}, {"flag", 20}, {"map", 20}};
    std::string inputMode = "choice";   // "choice" | "type"
    std::string sessionMode = "srs";    // "srs" | "free" | "mistakes"
    std::string region = "ALL";
};

struct SM2Result {
    Card card;
    std::string label;
};

struct DeckCounts {
    int newAvail = 0;
    int newTotal = 0;
    int learn = 0;
    int due = 0;
};

struct CrossDeckStats {
    int started = 0;
    int passed = 0;
    int64_t lastActivity = 0;
    std::vector<std::string> startedDecks;
};

inline int64_t nowMs() {
    using namespace std::chrono;
    return duration_cast<milliseconds>(system_clock::now().time_since_epoch()).count();
}

inline std::tm localTimeNow() {
    std::time_t t = std::time(nullptr);
    std::tm tm_val{};
#ifdef _WIN32
    localtime_s(&tm_val, &t);
#else
    localtime_r(&t, &tm_val);
#endif
    return tm_val;
}

inline std::string todayKey() {
    std::tm tm_val = localTimeNow();
    std::ostringstream oss;
    oss << (tm_val.tm_year + 1900) << "-"
        << std::setw(2) << std::setfill('0') << (tm_val.tm_mon + 1) << "-"
        << std::setw(2) << std::setfill('0') << tm_val.tm_mday;
    return oss.str();
}

inline int64_t startOfTodayMs() {
    std::tm tm_val = localTimeNow();
    tm_val.tm_hour = 0;
    tm_val.tm_min = 0;
    tm_val.tm_sec = 0;
    std::time_t t0 = std::mktime(&tm_val);
    return static_cast<int64_t>(t0) * 1000LL;
}

inline std::string weekdayRu(int wday) {
    static const char* names[7] = {"вс", "пн", "вт", "ср", "чт", "пт", "сб"};
    return (wday >= 0 && wday < 7) ? names[wday] : "";
}

// UTF-8 normalization supporting Latin + Cyrillic (А-Я -> а-я, Ё/ё -> е, punctuation -> space)
inline std::string normalizeText(const std::string& input) {
    std::string tmp;
    tmp.reserve(input.size());

    size_t i = 0;
    while (i < input.size()) {
        unsigned char b0 = static_cast<unsigned char>(input[i]);
        if (b0 < 0x80) {
            char c = static_cast<char>(b0);
            if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
            if (c == '\'' || c == '`' || c == '"' || c == '-') {
                tmp.push_back(' ');
            } else if (c == '\t' || c == '\n' || c == '\r') {
                tmp.push_back(' ');
            } else {
                tmp.push_back(c);
            }
            ++i;
        } else if ((b0 & 0xE0) == 0xC0 && i + 1 < input.size()) {
            unsigned char b1 = static_cast<unsigned char>(input[i + 1]);
            uint32_t cp = ((b0 & 0x1F) << 6) | (b1 & 0x3F);
            // Cyrillic uppercase А (0x0410) .. Я (0x042F) -> а (0x0430) .. я (0x044F)
            if (cp >= 0x0410 && cp <= 0x042F) {
                cp += 0x20;
            }
            // Ё (0x0401) or ё (0x0451) -> е (0x0435)
            if (cp == 0x0401 || cp == 0x0451) {
                cp = 0x0435;
            }
            // « (0x00AB), » (0x00BB) -> space
            if (cp == 0x00AB || cp == 0x00BB) {
                tmp.push_back(' ');
            } else {
                tmp.push_back(static_cast<char>(0xC0 | ((cp >> 6) & 0x1F)));
                tmp.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
            }
            i += 2;
        } else if ((b0 & 0xF0) == 0xE0 && i + 2 < input.size()) {
            unsigned char b1 = static_cast<unsigned char>(input[i + 1]);
            unsigned char b2 = static_cast<unsigned char>(input[i + 2]);
            uint32_t cp = ((b0 & 0x0F) << 12) | ((b1 & 0x3F) << 6) | (b2 & 0x3F);
            // ’ (0x2019), – (0x2013), — (0x2014) -> space
            if (cp == 0x2019 || cp == 0x2018 || cp == 0x2013 || cp == 0x2014) {
                tmp.push_back(' ');
            } else {
                tmp.push_back(static_cast<char>(b0));
                tmp.push_back(static_cast<char>(b1));
                tmp.push_back(static_cast<char>(b2));
            }
            i += 3;
        } else {
            tmp.push_back(static_cast<char>(b0));
            ++i;
        }
    }

    // Collapse multiple spaces and trim
    std::string out;
    out.reserve(tmp.size());
    bool prevSpace = true;
    for (char c : tmp) {
        if (c == ' ') {
            if (!prevSpace) {
                out.push_back(' ');
                prevSpace = true;
            }
        } else {
            out.push_back(c);
            prevSpace = false;
        }
    }
    if (!out.empty() && out.back() == ' ') out.pop_back();
    return out;
}

class SrsEngine {
public:
    const std::vector<std::string> DECKS = {"capital", "flag", "map"};

    SrsEngine(const std::string& countriesPath, const std::string& savePath)
        : countriesPath_(countriesPath), savePath_(savePath), rng_(std::random_device{}()) {
        loadCountries();
        resetToDefaultLocked();
        loadProgressFromDisk();
    }

    static SM2Result computeSM2(const Card& card, int quality, int64_t now = 0) {
        if (now == 0) now = nowMs();
        std::string st = card.state;
        int reps = card.reps;
        int interval = card.interval;
        double ease = card.ease;
        int lapses = card.lapses;
        int64_t nextDue = now;
        std::string label;

        if (quality == 1) {
            lapses = lapses + (st == "review" ? 1 : 0);
            reps = 0;
            interval = 0;
            ease = std::max(1.3, ease - 0.2);
            st = "learning";
            nextDue = now + 1 * MIN_MS;
            label = "1 мин";
        } else if (st == "new" || st == "learning") {
            if (quality == 2) {
                st = "learning";
                nextDue = now + 6 * MIN_MS;
                label = "6 мин";
            } else if (quality == 3) {
                if (reps == 0) {
                    reps = 1;
                    st = "learning";
                    nextDue = now + 10 * MIN_MS;
                    label = "10 мин";
                } else {
                    reps = 2;
                    st = "review";
                    interval = 1;
                    nextDue = now + 1 * DAY_MS;
                    label = "1 дн";
                }
            } else {
                reps = std::max(2, reps + 1);
                st = "review";
                interval = 4;
                ease = std::min(3.0, ease + 0.15);
                nextDue = now + 4 * DAY_MS;
                label = "4 дн";
            }
        } else {
            if (quality == 2) {
                interval = std::max(1, static_cast<int>(std::llround(interval * 1.2)));
                ease = std::max(1.3, ease - 0.15);
            } else if (quality == 3) {
                interval = interval < 1 ? 1 : (reps == 1 ? 6 : static_cast<int>(std::llround(interval * ease)));
            } else {
                interval = std::max(4, static_cast<int>(std::llround(interval * ease * 1.3)));
                ease = std::min(3.0, ease + 0.15);
            }
            reps += 1;
            st = "review";
            nextDue = now + static_cast<int64_t>(interval) * DAY_MS;
            if (interval >= 30) {
                std::ostringstream oss;
                oss << std::fixed << std::setprecision(1) << (interval / 30.0) << " мес";
                label = oss.str();
            } else {
                label = std::to_string(interval) + " дн";
            }
        }

        ease = std::round(ease * 100.0) / 100.0;
        Card out;
        out.state = st;
        out.reps = reps;
        out.interval = interval;
        out.ease = ease;
        out.lapses = lapses;
        out.due = nextDue;
        out.lastReview = now;
        return {out, label};
    }

    Json getStateSummary() {
        std::lock_guard<std::mutex> lock(mtx_);
        Json res = Json::object();
        res["version"] = 2;
        res["ownerUid"] = ownerUid_.empty() ? Json(nullptr) : Json(ownerUid_);
        res["updatedAt"] = updatedAt_;
        res["streak"] = streak_;
        res["lastStudyDay"] = lastStudyDay_.empty() ? Json(nullptr) : Json(lastStudyDay_);
        res["settings"] = settingsToJsonLocked();
        Json stats = Json::object();
        stats["totalReviews"] = totalReviews_;
        stats["totalCorrect"] = totalCorrect_;
        res["stats"] = stats;
        res["countriesCount"] = static_cast<int>(countries_.size());
        res["savePath"] = savePath_;
        Json counts = Json::object();
        for (const auto& d : DECKS) {
            counts[d] = countsToJson(getDeckCountsLocked(d));
        }
        res["counts"] = counts;
        return res;
    }

    Json updateSettings(const Json& patch) {
        std::lock_guard<std::mutex> lock(mtx_);
        if (patch.has("sessionMode") && patch.get("sessionMode").isString()) {
            std::string m = patch.get("sessionMode").asString();
            if (m == "srs" || m == "free" || m == "mistakes") settings_.sessionMode = m;
        }
        if (patch.has("region") && patch.get("region").isString()) {
            settings_.region = patch.get("region").asString();
        }
        if (patch.has("inputMode") && patch.get("inputMode").isString()) {
            std::string im = patch.get("inputMode").asString();
            if (im == "choice" || im == "type" || im == "typing") {
                settings_.inputMode = (im == "type") ? "typing" : im;
            }
        }
        if (patch.has("dailyNewLimit") && patch.get("dailyNewLimit").isNumber()) {
            int lim = patch.get("dailyNewLimit").asInt(20);
            settings_.dailyNewLimit = std::max(0, std::min(999, lim));
        }
        if (patch.has("deckLimits") && patch.get("deckLimits").isObject()) {
            const Json& dl = patch.get("deckLimits");
            for (const auto& d : DECKS) {
                if (dl.has(d) && dl.get(d).isNumber()) {
                    settings_.deckLimits[d] = std::max(0, std::min(999, dl.get(d).asInt(20)));
                }
            }
        }
        if (patch.has("voice") && patch.get("voice").isBool()) {
            settings_.voice = patch.get("voice").asBool();
            settings_.voiceSetByUser = true;
        }
        updatedAt_ = nowMs();
        saveProgressToDiskLocked();
        Json res = Json::object();
        res["ok"] = true;
        res["settings"] = settingsToJsonLocked();
        Json counts = Json::object();
        for (const auto& d : DECKS) counts[d] = countsToJson(getDeckCountsLocked(d));
        res["counts"] = counts;
        return res;
    }

    Json getQuestion(const std::string& deck) {
        std::lock_guard<std::mutex> lock(mtx_);
        std::string d = isValidDeck(deck) ? deck : "capital";
        Json res = Json::object();
        res["deck"] = d;
        res["streak"] = streak_;
        res["settings"] = settingsToJsonLocked();
        res["counts"] = countsToJson(getDeckCountsLocked(d));

        const Country* picked = pickNextCountryLocked(d, lastServedCountryCode_);
        if (!picked) {
            res["done"] = true;
            res["country"] = Json(nullptr);
            return res;
        }

        res["done"] = false;
        res["country"] = countryToJson(*picked);

        const Card& card = cards_.at(d + ":" + picked->code);
        res["card"] = cardToJson(card);

        CrossDeckStats cross = getCrossDeckStatsLocked(picked->code, d);
        Json crossArr = Json::array();
        for (const auto& sd : cross.startedDecks) crossArr.push_back(deckSingular(sd));
        res["otherDecks"] = crossArr;

        if (d == "capital" || d == "flag") {
            std::vector<const Country*> others;
            others.reserve(countries_.size());
            for (const auto& c : countries_) {
                if (c.code != picked->code) others.push_back(&c);
            }
            std::shuffle(others.begin(), others.end(), rng_);
            std::vector<const Country*> choices = {picked};
            for (size_t i = 0; i < 3 && i < others.size(); ++i) choices.push_back(others[i]);
            std::shuffle(choices.begin(), choices.end(), rng_);

            Json chArr = Json::array();
            for (const Country* c : choices) {
                Json item = Json::object();
                item["code"] = c->code;
                item["label"] = (d == "capital") ? c->capital : c->name;
                chArr.push_back(item);
            }
            res["choices"] = chArr;
        }
        return res;
    }

    Json submitAnswer(const Json& req) {
        std::lock_guard<std::mutex> lock(mtx_);
        std::string deck = req.get("deck").asString("capital");
        if (!isValidDeck(deck)) deck = "capital";
        std::string targetCode = req.get("countryCode").asString();
        const Country* target = findCountryLocked(targetCode);
        if (!target) {
            Json err = Json::object();
            err["error"] = "Unknown countryCode";
            return err;
        }

        bool isOk = false;
        std::string clickedCode = req.get("clickedCode").asString();
        std::string typedText = req.get("typedText").asString();
        bool giveUp = req.get("giveUp").asBool(false);
        bool usedHint = req.get("usedHint").asBool(false);

        if (giveUp) {
            isOk = false;
        } else if (!clickedCode.empty()) {
            isOk = (clickedCode == target->code);
        } else {
            isOk = checkTypedAnswer(deck, typedText, *target);
        }

        totalReviews_++;
        if (isOk) {
            totalCorrect_++;
            streak_++;
        } else {
            streak_ = 0;
        }
        lastStudyDay_ = todayKey();

        std::string key = deck + ":" + target->code;
        Card prev = cards_.at(key);

        Json res = Json::object();
        res["isOk"] = isOk;
        res["streak"] = streak_;
        res["country"] = countryToJson(*target);

        if (deck == "map") {
            // Automatic SRS on Map without 4 manual rating buttons
            lastServedCountryCode_ = target->code;
            if (prev.state == "new") incDailyNewUsedLocked("map");
            int autoQuality = isOk ? (usedHint ? 2 : 3) : 1;
            SM2Result sm2 = computeSM2(prev, autoQuality);
            cards_[key] = sm2.card;
            updatedAt_ = nowMs();
            saveProgressToDiskLocked();

            res["autoQuality"] = autoQuality;
            res["nextLabel"] = sm2.label;
            res["card"] = cardToJson(sm2.card);
            res["counts"] = countsToJson(getDeckCountsLocked("map"));
            res["usedHint"] = usedHint;
        } else {
            // Preview intervals for buttons 1..4 on Capital & Flag
            updatedAt_ = nowMs();
            saveProgressToDiskLocked();
            Json previews = Json::object();
            previews["1"] = computeSM2(prev, 1).label;
            previews["2"] = computeSM2(prev, 2).label;
            previews["3"] = computeSM2(prev, 3).label;
            previews["4"] = computeSM2(prev, 4).label;
            res["previews"] = previews;
            res["recommendedQuality"] = isOk ? 3 : 1;
        }
        return res;
    }

    Json rateCard(const Json& req) {
        std::lock_guard<std::mutex> lock(mtx_);
        std::string deck = req.get("deck").asString("capital");
        std::string code = req.get("countryCode").asString();
        int quality = std::max(1, std::min(4, req.get("quality").asInt(3)));

        if (!isValidDeck(deck) || !findCountryLocked(code)) {
            Json err = Json::object();
            err["error"] = "Invalid deck or countryCode";
            return err;
        }

        lastServedCountryCode_ = code;
        std::string key = deck + ":" + code;
        Card prev = cards_.at(key);
        if (prev.state == "new") incDailyNewUsedLocked(deck);
        SM2Result sm2 = computeSM2(prev, quality);
        cards_[key] = sm2.card;
        updatedAt_ = nowMs();
        saveProgressToDiskLocked();

        Json res = Json::object();
        res["ok"] = true;
        res["nextLabel"] = sm2.label;
        res["card"] = cardToJson(sm2.card);
        res["counts"] = countsToJson(getDeckCountsLocked(deck));
        return res;
    }

    Json getStats() {
        std::lock_guard<std::mutex> lock(mtx_);
        int64_t now = nowMs();
        int cNew = 0, cLearn = 0, cDue = 0, cMaster = 0;
        for (const auto& kv : cards_) {
            const Card& c = kv.second;
            bool isMastered = (c.state == "review" || c.reps >= 2);
            bool isNew = (c.state == "new" && c.reps == 0);
            if (isNew) cNew++;
            else if (isMastered) {
                cMaster++;
                if (c.due <= now) cDue++;
            } else {
                cLearn++;
            }
        }
        int acc = totalReviews_ > 0 ? static_cast<int>(std::llround((totalCorrect_ * 100.0) / totalReviews_)) : 0;

        Json res = Json::object();
        int totalCardsCount = static_cast<int>(cards_.size());
        res["total"] = totalCardsCount;
        res["totalCards"] = totalCardsCount;
        res["mastered"] = cMaster;
        res["learning"] = cLearn;
        res["due"] = cDue + cLearn;
        res["dueToday"] = cDue + cLearn;
        res["newCards"] = cNew;
        res["accuracy"] = acc;
        res["streak"] = streak_;
        res["totalReviews"] = totalReviews_;
        res["totalCorrect"] = totalCorrect_;

        // Region progress breakdown (per-card across all 3 country decks)
        Json regions = Json::object();
        for (const auto& c : countries_) {
            const std::string reg = c.region.empty() ? "Другое" : c.region;
            if (!regions.has(reg)) {
                Json r = Json::object();
                r["total"] = 0;
                r["mastered"] = 0;
                regions[reg] = r;
            }
            int tot = regions[reg].get("total").asInt(0) + static_cast<int>(DECKS.size());
            int mast = regions[reg].get("mastered").asInt(0);
            for (const auto& d : DECKS) {
                const Card& card = cards_.at(d + ":" + c.code);
                if (card.state == "review" || card.reps >= 2) mast++;
            }
            regions[reg]["total"] = tot;
            regions[reg]["mastered"] = mast;
        }
        res["regions"] = regions;

        // 7-day forecast
        Json forecast = Json::array();
        int64_t t0 = startOfTodayMs();
        for (int i = 0; i < 7; ++i) {
            int64_t dStart = t0 + static_cast<int64_t>(i) * DAY_MS;
            int64_t dEnd = dStart + DAY_MS;
            int count = 0;
            for (const auto& kv : cards_) {
                const Card& c = kv.second;
                if (c.state == "new") continue;
                if (i == 0 ? (c.due <= dEnd) : (c.due > dStart && c.due <= dEnd)) count++;
            }
            std::time_t tt = static_cast<std::time_t>(dStart / 1000LL);
            std::tm tm_val{};
#ifdef _WIN32
            localtime_s(&tm_val, &tt);
#else
            localtime_r(&tt, &tm_val);
#endif
            Json dayObj = Json::object();
            dayObj["label"] = (i == 0) ? "Сегодня" : weekdayRu(tm_val.tm_wday);
            dayObj["count"] = count;
            forecast.push_back(dayObj);
        }
        res["forecast"] = forecast;

        // Deck breakdown
        Json breakdown = Json::array();
        for (const auto& deck : DECKS) {
            int n = 0, l = 0, due = 0, m = 0;
            for (const auto& c : countries_) {
                const Card& card = cards_.at(deck + ":" + c.code);
                bool isMastered = (card.state == "review" || card.reps >= 2);
                bool isNew = (card.state == "new" && card.reps == 0);
                if (isNew) n++;
                else if (isMastered) {
                    m++;
                    if (card.due <= now) due++;
                } else {
                    l++;
                }
            }
            Json row = Json::object();
            row["deck"] = deck;
            row["name"] = deckNameRu(deck);
            row["new"] = n;
            row["learning"] = l;
            row["due"] = due;
            row["mastered"] = m;
            breakdown.push_back(row);
        }
        res["breakdown"] = breakdown;
        return res;
    }

    Json getCountries(const std::string& region, const std::string& query) {
        std::lock_guard<std::mutex> lock(mtx_);
        std::string normQ = normalizeText(query);
        Json arr = Json::array();
        for (const auto& c : countries_) {
            if (!region.empty() && region != "ALL" && c.region != region) continue;
            if (!normQ.empty()) {
                bool match = normalizeText(c.name).find(normQ) != std::string::npos ||
                             normalizeText(c.capital).find(normQ) != std::string::npos ||
                             normalizeText(c.region).find(normQ) != std::string::npos;
                if (!match) continue;
            }
            Json item = countryToJson(c);
            Json srs = Json::object();
            for (const auto& d : DECKS) {
                const Card& card = cards_.at(d + ":" + c.code);
                bool isMastered = (card.state == "review" || card.reps >= 2);
                bool isNew = (card.state == "new" && card.reps == 0);
                std::string uiState = isNew ? "new" : (isMastered ? "mastered" : "learning");
                Json sc = Json::object();
                sc["state"] = card.state;
                sc["reps"] = card.reps;
                sc["interval"] = card.interval;
                sc["status"] = isNew ? "new" : (isMastered ? "master" : "learn");
                srs[d] = sc;
                item[d + "State"] = uiState;
                item[d + "Reps"] = card.reps;
            }
            item["srs"] = srs;
            arr.push_back(item);
        }
        return arr;
    }

    Json exportStateJson() {
        std::lock_guard<std::mutex> lock(mtx_);
        return stateToJsonLocked();
    }

    Json importStateJson(const Json& incoming, const std::string& uid = "") {
        std::lock_guard<std::mutex> lock(mtx_);
        loadFromJsonLocked(incoming);
        if (!uid.empty()) ownerUid_ = uid;
        updatedAt_ = nowMs();
        saveProgressToDiskLocked();
        Json res = Json::object();
        res["ok"] = true;
        res["state"] = stateToJsonLocked();
        return res;
    }

    Json resetProgress(const std::string& uid = "") {
        std::lock_guard<std::mutex> lock(mtx_);
        resetToDefaultLocked();
        ownerUid_ = uid;
        resetAt_ = nowMs();
        updatedAt_ = nowMs();
        saveProgressToDiskLocked();
        Json res = Json::object();
        res["ok"] = true;
        res["state"] = stateToJsonLocked();
        return res;
    }

    // Compatible card-by-card merge with web/Firebase v2 progress state
    Json mergeRemoteState(const Json& remoteRaw, const std::string& uid) {
        std::lock_guard<std::mutex> lock(mtx_);
        bool isValidRemote = remoteRaw.isObject() && remoteRaw.get("version").asInt(0) == 2 && remoteRaw.get("cards").isObject();
        bool isDifferentOwner = !ownerUid_.empty() && !uid.empty() && ownerUid_ != uid;

        if (!isValidRemote) {
            if (isDifferentOwner) resetToDefaultLocked();
            if (!uid.empty()) ownerUid_ = uid;
            saveProgressToDiskLocked();
            return stateToJsonLocked();
        }
        if (isDifferentOwner) {
            loadFromJsonLocked(remoteRaw);
            ownerUid_ = uid;
            saveProgressToDiskLocked();
            return stateToJsonLocked();
        }

        int64_t remResetAt = remoteRaw.get("resetAt").asInt64(0);
        int64_t effectiveResetAt = std::max(resetAt_, remResetAt);
        const Json& remCards = remoteRaw.get("cards");

        for (auto& kv : cards_) {
            Card lc = kv.second;
            Card rc = remCards.has(kv.first) ? cardFromJson(remCards.get(kv.first)) : Card{};
            if (lc.lastReview < effectiveResetAt) lc = Card{};
            if (rc.lastReview < effectiveResetAt) rc = Card{};

            if (rc.lastReview > lc.lastReview) {
                kv.second = rc;
            } else if (lc.lastReview > rc.lastReview) {
                kv.second = lc;
            } else {
                kv.second = (rc.state != "new" && lc.state == "new") ? rc : lc;
            }
        }

        // Merge dailyNew
        const Json& remDaily = remoteRaw.get("dailyNew");
        if (remDaily.isObject()) {
            for (const auto& dkv : remDaily.asObject()) {
                const std::string& day = dkv.first;
                const Json& rd = dkv.second;
                auto& ld = dailyNew_[day];
                for (const auto& dk : DECKS) {
                    ld[dk] = std::max(ld[dk], rd.get(dk).asInt(0));
                }
            }
        }

        int64_t remUpdated = remoteRaw.get("updatedAt").asInt64(0);
        bool remNewer = remUpdated >= updatedAt_;

        const Json& rStats = remoteRaw.get("stats");
        int rRev = rStats.get("totalReviews").asInt(0);
        int rCor = rStats.get("totalCorrect").asInt(0);
        if (effectiveResetAt > 0 && effectiveResetAt >= std::min(updatedAt_, remUpdated)) {
            if (remNewer) {
                totalReviews_ = rRev;
                totalCorrect_ = rCor;
            }
        } else {
            totalReviews_ = std::max(totalReviews_, rRev);
            totalCorrect_ = std::max(totalCorrect_, rCor);
        }
        totalCorrect_ = std::min(totalCorrect_, totalReviews_);

        std::string rLastDay = remoteRaw.get("lastStudyDay").asString();
        int rStreak = remoteRaw.get("streak").asInt(0);
        if (effectiveResetAt > 0 && effectiveResetAt >= std::min(updatedAt_, remUpdated)) {
            if (remNewer) {
                lastStudyDay_ = rLastDay;
                streak_ = rStreak;
            }
        } else if (!rLastDay.empty() && (lastStudyDay_.empty() || rLastDay > lastStudyDay_)) {
            lastStudyDay_ = rLastDay;
            streak_ = rStreak;
        } else if (!rLastDay.empty() && rLastDay == lastStudyDay_ && remNewer) {
            streak_ = rStreak;
        }

        if (remNewer && remoteRaw.get("settings").isObject()) {
            applySettingsFromJsonLocked(remoteRaw.get("settings"));
        }

        resetAt_ = effectiveResetAt;
        updatedAt_ = std::max(updatedAt_, remUpdated);
        if (!uid.empty()) ownerUid_ = uid;
        saveProgressToDiskLocked();
        return stateToJsonLocked();
    }

    std::string exportAnkiCsv() {
        std::lock_guard<std::mutex> lock(mtx_);
        auto esc = [](const std::string& s) {
            std::string out = "\"";
            for (char c : s) {
                if (c == '"') out += "\"\"";
                else out.push_back(c);
            }
            out.push_back('"');
            return out;
        };
        std::ostringstream oss;
        oss << "\xEF\xBB\xBF"; // UTF-8 BOM
        for (const auto& c : countries_) {
            std::string upper = c.code;
            std::transform(upper.begin(), upper.end(), upper.begin(), [](unsigned char ch) { return static_cast<char>(std::toupper(ch)); });
            std::string frontCap = "<b>Столица страны:</b><br><span style=\"font-size:22px\">" + c.name + "</span>";
            std::string backCap = "<b>" + c.capital + "</b><br><small>" + c.region + " · " + upper + "</small>";
            oss << esc(frontCap) << "," << esc(backCap) << "\n";

            std::string frontFlag = "<img src=\"https://flagcdn.com/w320/" + c.code + ".png\" style=\"max-width:220px\"><br><small>Какая это страна?</small>";
            std::string backFlag = "<b>" + c.name + "</b><br>Столица: " + c.capital + " (" + c.region + ")";
            oss << esc(frontFlag) << "," << esc(backFlag) << "\n";
        }
        return oss.str();
    }

private:
    std::string countriesPath_;
    std::string savePath_;
    std::vector<Country> countries_;
    std::map<std::string, size_t> countryByCode_;

    std::string ownerUid_;
    int64_t resetAt_ = 0;
    int64_t updatedAt_ = 0;
    int streak_ = 0;
    std::string lastStudyDay_;
    std::map<std::string, std::map<std::string, int>> dailyNew_;
    int totalReviews_ = 0;
    int totalCorrect_ = 0;
    Settings settings_;
    std::map<std::string, Card> cards_;
    std::string lastServedCountryCode_;

    std::mt19937 rng_;
    std::mutex mtx_;

    bool isValidDeck(const std::string& d) const {
        return d == "capital" || d == "flag" || d == "map";
    }
    static std::string deckNameRu(const std::string& d) {
        if (d == "capital") return "Столицы";
        if (d == "flag") return "Флаги";
        return "Карта";
    }
    static std::string deckSingular(const std::string& d) {
        if (d == "capital") return "столица";
        if (d == "flag") return "флаг";
        return "карта";
    }

    void loadCountries() {
        std::ifstream ifs(countriesPath_);
        if (!ifs) throw std::runtime_error("Cannot open countries database: " + countriesPath_);
        std::ostringstream ss;
        ss << ifs.rdbuf();
        Json root = Json::parse(ss.str());
        if (!root.isArray()) throw std::runtime_error("countries.json must be a JSON array");

        countries_.clear();
        countryByCode_.clear();
        for (const auto& item : root.asArray()) {
            Country c;
            c.code = item.get("code").asString();
            c.num = item.get("num").asString();
            c.name = item.get("name").asString();
            c.capital = item.get("capital").asString();
            c.region = item.get("region").asString();
            c.lon = item.get("lon").asDouble();
            c.lat = item.get("lat").asDouble();
            c.small = item.get("small").asBool(false);
            for (const auto& a : item.get("altNames").asArray()) c.altNames.push_back(a.asString());
            for (const auto& a : item.get("altCapitals").asArray()) c.altCapitals.push_back(a.asString());
            countryByCode_[c.code] = countries_.size();
            countries_.push_back(std::move(c));
        }
    }

    const Country* findCountryLocked(const std::string& code) const {
        auto it = countryByCode_.find(code);
        return (it == countryByCode_.end()) ? nullptr : &countries_[it->second];
    }

    void resetToDefaultLocked() {
        ownerUid_.clear();
        resetAt_ = 0;
        updatedAt_ = nowMs();
        streak_ = 0;
        lastStudyDay_.clear();
        dailyNew_.clear();
        totalReviews_ = 0;
        totalCorrect_ = 0;
        settings_ = Settings{};
        cards_.clear();
        for (const auto& c : countries_) {
            for (const auto& d : DECKS) {
                cards_[d + ":" + c.code] = Card{};
            }
        }
    }

    void loadProgressFromDisk() {
        std::ifstream ifs(savePath_);
        if (!ifs) return;
        try {
            std::ostringstream ss;
            ss << ifs.rdbuf();
            Json parsed = Json::parse(ss.str());
            loadFromJsonLocked(parsed);
        } catch (...) {
            // Keep default state if save file is corrupt
        }
    }

    void saveProgressToDiskLocked() {
        try {
            std::ofstream ofs(savePath_, std::ios::trunc);
            if (ofs) {
                ofs << stateToJsonLocked().dump(false);
            }
        } catch (...) {}
    }

    static Card cardFromJson(const Json& j) {
        Card c;
        if (!j.isObject()) return c;
        c.state = j.get("state").asString("new");
        c.reps = j.get("reps").asInt(0);
        c.interval = j.get("interval").asInt(0);
        c.ease = j.get("ease").asDouble(2.5);
        c.lapses = j.get("lapses").asInt(0);
        c.due = j.get("due").asInt64(0);
        c.lastReview = j.get("lastReview").asInt64(0);
        return c;
    }

    static Json cardToJson(const Card& c) {
        Json j = Json::object();
        j["state"] = c.state;
        j["reps"] = c.reps;
        j["interval"] = c.interval;
        j["ease"] = c.ease;
        j["lapses"] = c.lapses;
        j["due"] = c.due;
        j["lastReview"] = c.lastReview;
        return j;
    }

    static Json countryToJson(const Country& c) {
        Json j = Json::object();
        j["code"] = c.code;
        j["num"] = c.num;
        j["name"] = c.name;
        j["capital"] = c.capital;
        j["region"] = c.region;
        j["lon"] = c.lon;
        j["lat"] = c.lat;
        j["small"] = c.small;
        return j;
    }

    static Json countsToJson(const DeckCounts& cnt) {
        Json j = Json::object();
        j["newAvail"] = cnt.newAvail;
        j["newTotal"] = cnt.newTotal;
        j["learn"] = cnt.learn;
        j["due"] = cnt.due;
        return j;
    }

    int getDeckLimitLocked(const std::string& deck) const {
        auto it = settings_.deckLimits.find(deck);
        if (it != settings_.deckLimits.end()) return it->second;
        return settings_.dailyNewLimit;
    }

    Json settingsToJsonLocked() const {
        Json s = Json::object();
        s["voice"] = settings_.voice;
        s["voiceSetByUser"] = settings_.voiceSetByUser;
        s["dailyNewLimit"] = settings_.dailyNewLimit;
        Json dl = Json::object();
        for (const auto& d : DECKS) dl[d] = getDeckLimitLocked(d);
        s["deckLimits"] = dl;
        s["inputMode"] = settings_.inputMode;
        s["sessionMode"] = settings_.sessionMode;
        s["region"] = settings_.region;
        return s;
    }

    void applySettingsFromJsonLocked(const Json& s) {
        if (!s.isObject()) return;
        settings_.voiceSetByUser = s.get("voiceSetByUser").asBool(false);
        settings_.voice = settings_.voiceSetByUser ? s.get("voice").asBool(false) : false;
        int lim = s.get("dailyNewLimit").asInt(20);
        settings_.dailyNewLimit = std::max(0, std::min(999, lim));
        if (s.has("deckLimits") && s.get("deckLimits").isObject()) {
            const Json& dl = s.get("deckLimits");
            for (const auto& d : DECKS) {
                if (dl.has(d) && dl.get(d).isNumber()) {
                    settings_.deckLimits[d] = std::max(0, std::min(999, dl.get(d).asInt(settings_.dailyNewLimit)));
                }
            }
        } else {
            for (const auto& d : DECKS) settings_.deckLimits[d] = settings_.dailyNewLimit;
        }
        std::string im = s.get("inputMode").asString("choice");
        if (im == "choice" || im == "type" || im == "typing") {
            settings_.inputMode = (im == "type") ? "typing" : im;
        }
        std::string sm = s.get("sessionMode").asString("srs");
        if (sm == "srs" || sm == "free" || sm == "mistakes") settings_.sessionMode = sm;
        std::string reg = s.get("region").asString("ALL");
        if (!reg.empty()) settings_.region = reg;
    }

    Json stateToJsonLocked() const {
        Json root = Json::object();
        root["version"] = 2;
        root["ownerUid"] = ownerUid_.empty() ? Json(nullptr) : Json(ownerUid_);
        root["resetAt"] = resetAt_;
        root["updatedAt"] = updatedAt_;
        root["streak"] = streak_;
        root["lastStudyDay"] = lastStudyDay_.empty() ? Json(nullptr) : Json(lastStudyDay_);

        Json dn = Json::object();
        for (const auto& dayKv : dailyNew_) {
            Json dObj = Json::object();
            for (const auto& dk : DECKS) {
                auto it = dayKv.second.find(dk);
                dObj[dk] = (it != dayKv.second.end()) ? it->second : 0;
            }
            dn[dayKv.first] = dObj;
        }
        root["dailyNew"] = dn;

        Json stats = Json::object();
        stats["totalReviews"] = totalReviews_;
        stats["totalCorrect"] = totalCorrect_;
        root["stats"] = stats;
        root["settings"] = settingsToJsonLocked();

        Json cs = Json::object();
        for (const auto& kv : cards_) {
            cs[kv.first] = cardToJson(kv.second);
        }
        root["cards"] = cs;
        return root;
    }

    void loadFromJsonLocked(const Json& s) {
        if (!s.isObject()) return;
        resetToDefaultLocked();
        ownerUid_ = s.get("ownerUid").asString();
        resetAt_ = s.get("resetAt").asInt64(0);
        updatedAt_ = s.get("updatedAt").asInt64(nowMs());
        streak_ = s.get("streak").asInt(0);
        lastStudyDay_ = s.get("lastStudyDay").asString();
        if (s.get("stats").isObject()) {
            totalReviews_ = s.get("stats").get("totalReviews").asInt(0);
            totalCorrect_ = s.get("stats").get("totalCorrect").asInt(0);
        }
        applySettingsFromJsonLocked(s.get("settings"));

        if (s.get("dailyNew").isObject()) {
            for (const auto& kv : s.get("dailyNew").asObject()) {
                for (const auto& d : DECKS) {
                    dailyNew_[kv.first][d] = kv.second.get(d).asInt(0);
                }
            }
        }
        if (s.get("cards").isObject()) {
            const Json& srcCards = s.get("cards");
            for (auto& kv : cards_) {
                if (srcCards.has(kv.first)) {
                    kv.second = cardFromJson(srcCards.get(kv.first));
                }
            }
        }
    }

    std::vector<const Country*> getFilteredCountriesLocked() const {
        std::vector<const Country*> list;
        list.reserve(countries_.size());
        for (const auto& c : countries_) {
            if (settings_.region == "ALL" || c.region == settings_.region) {
                list.push_back(&c);
            }
        }
        return list;
    }

    int getDailyNewUsedLocked(const std::string& deck) const {
        auto it = dailyNew_.find(todayKey());
        if (it == dailyNew_.end()) return 0;
        auto dit = it->second.find(deck);
        return (dit == it->second.end()) ? 0 : dit->second;
    }

    void incDailyNewUsedLocked(const std::string& deck) {
        dailyNew_[todayKey()][deck]++;
    }

    DeckCounts getDeckCountsLocked(const std::string& deck) const {
        auto list = getFilteredCountriesLocked();
        int64_t now = nowMs();
        int cNew = 0, cLearn = 0, cDue = 0;
        for (const Country* c : list) {
            const Card& card = cards_.at(deck + ":" + c->code);
            if (card.state == "new") cNew++;
            else if (card.state == "learning") cLearn++; // All learning cards counted!
            else if (card.state == "review" && card.due <= now) cDue++;
        }
        int deckLim = getDeckLimitLocked(deck);
        int remNew = (deckLim == 0) ? cNew : std::max(0, deckLim - getDailyNewUsedLocked(deck));
        return {std::min(cNew, remNew), cNew, cLearn, cDue};
    }

    CrossDeckStats getCrossDeckStatsLocked(const std::string& code, const std::string& excludeDeck) const {
        CrossDeckStats st;
        for (const auto& d : DECKS) {
            if (d == excludeDeck) continue;
            const Card& card = cards_.at(d + ":" + code);
            if (card.state != "new") {
                st.started++;
                st.startedDecks.push_back(d);
                if (card.state == "review") st.passed++;
                if (card.lastReview > st.lastActivity) st.lastActivity = card.lastReview;
            }
        }
        return st;
    }

    const Country* pickPriorityNewCountryLocked(const std::string& deck, const std::vector<const Country*>& list, const std::string& avoidCode) {
        std::vector<std::pair<const Country*, CrossDeckStats>> withOther;
        std::vector<const Country*> untouched;

        for (const Country* c : list) {
            if (cards_.at(deck + ":" + c->code).state != "new") continue;
            CrossDeckStats st = getCrossDeckStatsLocked(c->code, deck);
            if (st.started > 0) withOther.emplace_back(c, std::move(st));
            else untouched.push_back(c);
        }

        if (!withOther.empty()) {
            std::vector<std::pair<const Country*, CrossDeckStats>> pool;
            for (const auto& p : withOther) {
                if (avoidCode.empty() || p.first->code != avoidCode) pool.push_back(p);
            }
            if (pool.empty()) pool = withOther;
            std::sort(pool.begin(), pool.end(), [](const auto& a, const auto& b) {
                if (a.second.started != b.second.started) return a.second.started > b.second.started;
                if (a.second.passed != b.second.passed) return a.second.passed > b.second.passed;
                return a.second.lastActivity > b.second.lastActivity;
            });
            return pool.front().first;
        }

        if (untouched.empty()) return nullptr;
        std::vector<const Country*> pool;
        for (const Country* c : untouched) {
            if (avoidCode.empty() || c->code != avoidCode) pool.push_back(c);
        }
        if (pool.empty()) pool = untouched;
        std::uniform_int_distribution<size_t> dist(0, pool.size() - 1);
        return pool[dist(rng_)];
    }

    const Country* pickNextCountryLocked(const std::string& deck, const std::string& avoidCode) {
        auto list = getFilteredCountriesLocked();
        if (list.empty()) return nullptr;
        int64_t now = nowMs();

        if (settings_.sessionMode == "mistakes") {
            std::vector<const Country*> m;
            for (const Country* c : list) {
                if (cards_.at(deck + ":" + c->code).lapses > 0) m.push_back(c);
            }
            const auto& basePool = m.empty() ? list : m;
            std::vector<const Country*> src;
            for (const Country* c : basePool) {
                if (avoidCode.empty() || c->code != avoidCode) src.push_back(c);
            }
            if (src.empty()) src = basePool;
            std::uniform_int_distribution<size_t> dist(0, src.size() - 1);
            return src[dist(rng_)];
        }

        if (settings_.sessionMode == "free") {
            std::vector<const Country*> src;
            for (const Country* c : list) {
                if (avoidCode.empty() || c->code != avoidCode) src.push_back(c);
            }
            if (src.empty()) src = list;
            std::uniform_int_distribution<size_t> dist(0, src.size() - 1);
            return src[dist(rng_)];
        }

        // 1. Due learning cards
        std::vector<const Country*> learnDue;
        for (const Country* c : list) {
            const Card& card = cards_.at(deck + ":" + c->code);
            if (card.state == "learning" && card.due <= now) learnDue.push_back(c);
        }
        if (!learnDue.empty()) {
            std::sort(learnDue.begin(), learnDue.end(), [&](const Country* a, const Country* b) {
                return cards_.at(deck + ":" + a->code).due < cards_.at(deck + ":" + b->code).due;
            });
            for (const Country* c : learnDue) {
                if (avoidCode.empty() || c->code != avoidCode) return c;
            }
            return learnDue.front();
        }

        // 2. Due review cards
        std::vector<const Country*> revDue;
        for (const Country* c : list) {
            const Card& card = cards_.at(deck + ":" + c->code);
            if (card.state == "review" && card.due <= now) revDue.push_back(c);
        }
        if (!revDue.empty()) {
            std::sort(revDue.begin(), revDue.end(), [&](const Country* a, const Country* b) {
                return cards_.at(deck + ":" + a->code).due < cards_.at(deck + ":" + b->code).due;
            });
            for (const Country* c : revDue) {
                if (avoidCode.empty() || c->code != avoidCode) return c;
            }
            return revDue.front();
        }

        // 3. Prioritized new cards (within per-deck daily limit; 0 = unlimited)
        int deckLim = getDeckLimitLocked(deck);
        if (deckLim == 0 || getDailyNewUsedLocked(deck) < deckLim) {
            const Country* pickedNew = pickPriorityNewCountryLocked(deck, list, avoidCode);
            if (pickedNew) return pickedNew;
        }

        // 4. Upcoming learning cards (wait steps)
        std::vector<const Country*> soonLearn;
        for (const Country* c : list) {
            if (cards_.at(deck + ":" + c->code).state == "learning") soonLearn.push_back(c);
        }
        if (!soonLearn.empty()) {
            std::sort(soonLearn.begin(), soonLearn.end(), [&](const Country* a, const Country* b) {
                return cards_.at(deck + ":" + a->code).due < cards_.at(deck + ":" + b->code).due;
            });
            for (const Country* c : soonLearn) {
                if (avoidCode.empty() || c->code != avoidCode) return c;
            }
            return soonLearn.front();
        }

        return nullptr;
    }

    static bool checkTypedAnswer(const std::string& deck, const std::string& userText, const Country& country) {
        std::string norm = normalizeText(userText);
        if (norm.empty()) return false;
        std::vector<std::string> targets;
        if (deck == "capital") {
            targets.push_back(country.capital);
            for (const auto& a : country.altCapitals) targets.push_back(a);
        } else {
            targets.push_back(country.name);
            for (const auto& a : country.altNames) targets.push_back(a);
        }
        for (const auto& t : targets) {
            if (normalizeText(t) == norm) return true;
        }
        return false;
    }
};

} // namespace gm
