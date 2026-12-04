CXX ?= g++
CXXFLAGS = -std=c++17 -O2 -Wall -Wextra -pthread
TARGET = geomaster_server

all: $(TARGET)

$(TARGET): main.cpp json_util.hpp srs_engine.hpp http_server.hpp
	$(CXX) $(CXXFLAGS) main.cpp -o $(TARGET)

clean:
	rm -f $(TARGET) $(TARGET).exe
