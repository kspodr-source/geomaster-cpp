#pragma once

#include <cmath>
#include <cstdint>
#include <iomanip>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace gm {

class Json {
public:
    enum class Type { Null, Bool, Number, String, Array, Object };

    using Array = std::vector<Json>;
    using Object = std::map<std::string, Json>;

private:
    Type type_ = Type::Null;
    bool bool_val_ = false;
    double num_val_ = 0.0;
    bool is_int_ = false;
    int64_t int_val_ = 0;
    std::string str_val_;
    Array arr_val_;
    Object obj_val_;

public:
    Json() : type_(Type::Null) {}
    Json(std::nullptr_t) : type_(Type::Null) {}
    Json(bool b) : type_(Type::Bool), bool_val_(b) {}
    Json(int v) : type_(Type::Number), num_val_(static_cast<double>(v)), is_int_(true), int_val_(v) {}
    Json(int64_t v) : type_(Type::Number), num_val_(static_cast<double>(v)), is_int_(true), int_val_(v) {}
    Json(double v) : type_(Type::Number), num_val_(v), is_int_(false), int_val_(static_cast<int64_t>(v)) {}
    Json(const char* s) : type_(Type::String), str_val_(s ? s : "") {}
    Json(std::string s) : type_(Type::String), str_val_(std::move(s)) {}
    Json(Array a) : type_(Type::Array), arr_val_(std::move(a)) {}
    Json(Object o) : type_(Type::Object), obj_val_(std::move(o)) {}

    static Json array() { return Json(Array{}); }
    static Json object() { return Json(Object{}); }

    Type type() const { return type_; }
    bool isNull() const { return type_ == Type::Null; }
    bool isBool() const { return type_ == Type::Bool; }
    bool isNumber() const { return type_ == Type::Number; }
    bool isString() const { return type_ == Type::String; }
    bool isArray() const { return type_ == Type::Array; }
    bool isObject() const { return type_ == Type::Object; }

    bool asBool(bool def = false) const { return isBool() ? bool_val_ : def; }
    double asDouble(double def = 0.0) const { return isNumber() ? num_val_ : def; }
    int64_t asInt64(int64_t def = 0) const {
        if (!isNumber()) return def;
        return is_int_ ? int_val_ : static_cast<int64_t>(std::llround(num_val_));
    }
    int asInt(int def = 0) const { return static_cast<int>(asInt64(def)); }
    const std::string& asString() const {
        static const std::string empty;
        return isString() ? str_val_ : empty;
    }
    std::string asString(const std::string& def) const { return isString() ? str_val_ : def; }

    const Array& asArray() const {
        static const Array empty;
        return isArray() ? arr_val_ : empty;
    }
    Array& asArrayMut() {
        if (!isArray()) { type_ = Type::Array; arr_val_.clear(); }
        return arr_val_;
    }
    const Object& asObject() const {
        static const Object empty;
        return isObject() ? obj_val_ : empty;
    }
    Object& asObjectMut() {
        if (!isObject()) { type_ = Type::Object; obj_val_.clear(); }
        return obj_val_;
    }

    void push_back(Json v) {
        asArrayMut().push_back(std::move(v));
    }

    bool has(const std::string& key) const {
        return isObject() && obj_val_.find(key) != obj_val_.end();
    }

    const Json& get(const std::string& key) const {
        static const Json null_json;
        if (!isObject()) return null_json;
        auto it = obj_val_.find(key);
        return it == obj_val_.end() ? null_json : it->second;
    }

    Json& operator[](const std::string& key) {
        return asObjectMut()[key];
    }

    static std::string escapeString(const std::string& s) {
        std::string out;
        out.reserve(s.size() + 8);
        out.push_back('"');
        for (unsigned char c : s) {
            switch (c) {
                case '"': out += "\\\""; break;
                case '\\': out += "\\\\"; break;
                case '\b': out += "\\b"; break;
                case '\f': out += "\\f"; break;
                case '\n': out += "\\n"; break;
                case '\r': out += "\\r"; break;
                case '\t': out += "\\t"; break;
                default:
                    if (c < 0x20) {
                        std::ostringstream oss;
                        oss << "\\u" << std::hex << std::setw(4) << std::setfill('0') << static_cast<int>(c);
                        out += oss.str();
                    } else {
                        out.push_back(static_cast<char>(c));
                    }
            }
        }
        out.push_back('"');
        return out;
    }

    std::string dump(bool pretty = false, int indent = 0) const {
        std::string out;
        dumpImpl(out, pretty, indent);
        return out;
    }

private:
    void dumpImpl(std::string& out, bool pretty, int indent) const {
        auto pad = [&](int n) { out.append(static_cast<size_t>(n), ' '); };
        switch (type_) {
            case Type::Null:
                out += "null";
                break;
            case Type::Bool:
                out += (bool_val_ ? "true" : "false");
                break;
            case Type::Number:
                if (is_int_) {
                    out += std::to_string(int_val_);
                } else if (!std::isfinite(num_val_)) {
                    out += "0";
                } else {
                    std::ostringstream oss;
                    oss << std::setprecision(12) << num_val_;
                    out += oss.str();
                }
                break;
            case Type::String:
                out += escapeString(str_val_);
                break;
            case Type::Array: {
                out.push_back('[');
                for (size_t i = 0; i < arr_val_.size(); ++i) {
                    if (i > 0) out.push_back(',');
                    if (pretty) { out.push_back('\n'); pad(indent + 2); }
                    arr_val_[i].dumpImpl(out, pretty, indent + 2);
                }
                if (pretty && !arr_val_.empty()) { out.push_back('\n'); pad(indent); }
                out.push_back(']');
                break;
            }
            case Type::Object: {
                out.push_back('{');
                size_t i = 0;
                for (const auto& kv : obj_val_) {
                    if (i++ > 0) out.push_back(',');
                    if (pretty) { out.push_back('\n'); pad(indent + 2); }
                    out += escapeString(kv.first);
                    out += (pretty ? ": " : ":");
                    kv.second.dumpImpl(out, pretty, indent + 2);
                }
                if (pretty && !obj_val_.empty()) { out.push_back('\n'); pad(indent); }
                out.push_back('}');
                break;
            }
        }
    }

    struct Parser {
        const std::string& src;
        size_t pos = 0;

        void skipWs() {
            while (pos < src.size() && (src[pos] == ' ' || src[pos] == '\t' || src[pos] == '\r' || src[pos] == '\n')) {
                ++pos;
            }
        }

        char peek() {
            skipWs();
            if (pos >= src.size()) throw std::runtime_error("Unexpected end of JSON");
            return src[pos];
        }

        Json parseValue() {
            char c = peek();
            if (c == 'n') return parseNull();
            if (c == 't' || c == 'f') return parseBool();
            if (c == '"') return Json(parseString());
            if (c == '[') return parseArray();
            if (c == '{') return parseObject();
            if (c == '-' || (c >= '0' && c <= '9')) return parseNumber();
            throw std::runtime_error(std::string("Unexpected token in JSON: ") + c);
        }

        Json parseNull() {
            if (src.compare(pos, 4, "null") != 0) throw std::runtime_error("Invalid null");
            pos += 4;
            return Json(nullptr);
        }

        Json parseBool() {
            if (src.compare(pos, 4, "true") == 0) { pos += 4; return Json(true); }
            if (src.compare(pos, 5, "false") == 0) { pos += 5; return Json(false); }
            throw std::runtime_error("Invalid bool");
        }

        static void appendUtf8(std::string& out, uint32_t cp) {
            if (cp <= 0x7F) {
                out.push_back(static_cast<char>(cp));
            } else if (cp <= 0x7FF) {
                out.push_back(static_cast<char>(0xC0 | ((cp >> 6) & 0x1F)));
                out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
            } else if (cp <= 0xFFFF) {
                out.push_back(static_cast<char>(0xE0 | ((cp >> 12) & 0x0F)));
                out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
                out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
            } else {
                out.push_back(static_cast<char>(0xF0 | ((cp >> 18) & 0x07)));
                out.push_back(static_cast<char>(0x80 | ((cp >> 12) & 0x3F)));
                out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
                out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
            }
        }

        uint32_t parseHex4() {
            if (pos + 4 > src.size()) throw std::runtime_error("Invalid unicode escape");
            uint32_t val = 0;
            for (int i = 0; i < 4; ++i) {
                char c = src[pos++];
                val <<= 4;
                if (c >= '0' && c <= '9') val |= static_cast<uint32_t>(c - '0');
                else if (c >= 'a' && c <= 'f') val |= static_cast<uint32_t>(c - 'a' + 10);
                else if (c >= 'A' && c <= 'F') val |= static_cast<uint32_t>(c - 'A' + 10);
                else throw std::runtime_error("Invalid hex digit");
            }
            return val;
        }

        std::string parseString() {
            if (src[pos] != '"') throw std::runtime_error("Expected '\"'");
            ++pos;
            std::string out;
            while (pos < src.size()) {
                char c = src[pos++];
                if (c == '"') return out;
                if (c == '\\') {
                    if (pos >= src.size()) throw std::runtime_error("Unterminated escape");
                    char e = src[pos++];
                    switch (e) {
                        case '"': out.push_back('"'); break;
                        case '\\': out.push_back('\\'); break;
                        case '/': out.push_back('/'); break;
                        case 'b': out.push_back('\b'); break;
                        case 'f': out.push_back('\f'); break;
                        case 'n': out.push_back('\n'); break;
                        case 'r': out.push_back('\r'); break;
                        case 't': out.push_back('\t'); break;
                        case 'u': {
                            uint32_t cp = parseHex4();
                            if (cp >= 0xD800 && cp <= 0xDBFF && pos + 2 <= src.size() && src[pos] == '\\' && src[pos + 1] == 'u') {
                                pos += 2;
                                uint32_t low = parseHex4();
                                cp = 0x10000 + (((cp - 0xD800) << 10) | (low - 0xDC00));
                            }
                            appendUtf8(out, cp);
                            break;
                        }
                        default:
                            out.push_back(e);
                    }
                } else {
                    out.push_back(c);
                }
            }
            throw std::runtime_error("Unterminated string");
        }

        Json parseNumber() {
            size_t start = pos;
            bool is_float = false;
            if (src[pos] == '-') ++pos;
            while (pos < src.size() && src[pos] >= '0' && src[pos] <= '9') ++pos;
            if (pos < src.size() && src[pos] == '.') {
                is_float = true;
                ++pos;
                while (pos < src.size() && src[pos] >= '0' && src[pos] <= '9') ++pos;
            }
            if (pos < src.size() && (src[pos] == 'e' || src[pos] == 'E')) {
                is_float = true;
                ++pos;
                if (pos < src.size() && (src[pos] == '+' || src[pos] == '-')) ++pos;
                while (pos < src.size() && src[pos] >= '0' && src[pos] <= '9') ++pos;
            }
            std::string token = src.substr(start, pos - start);
            if (!is_float) {
                try {
                    return Json(static_cast<int64_t>(std::stoll(token)));
                } catch (...) {}
            }
            return Json(std::stod(token));
        }

        Json parseArray() {
            ++pos; // '['
            Json arr = Json::array();
            if (peek() == ']') { ++pos; return arr; }
            while (true) {
                arr.push_back(parseValue());
                char c = peek();
                if (c == ']') { ++pos; break; }
                if (c != ',') throw std::runtime_error("Expected ',' or ']' in array");
                ++pos;
            }
            return arr;
        }

        Json parseObject() {
            ++pos; // '{'
            Json obj = Json::object();
            if (peek() == '}') { ++pos; return obj; }
            while (true) {
                if (peek() != '"') throw std::runtime_error("Expected key string in object");
                std::string k = parseString();
                if (peek() != ':') throw std::runtime_error("Expected ':' in object");
                ++pos;
                obj[k] = parseValue();
                char c = peek();
                if (c == '}') { ++pos; break; }
                if (c != ',') throw std::runtime_error("Expected ',' or '}' in object");
                ++pos;
            }
            return obj;
        }
    };

public:
    static Json parse(const std::string& text) {
        Parser p{text, 0};
        return p.parseValue();
    }
};

} // namespace gm
