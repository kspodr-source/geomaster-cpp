cmake_minimum_required(VERSION 3.14)
project(GeoMasterBackend LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(Threads REQUIRED)

add_executable(geomaster_server main.cpp)
target_link_libraries(geomaster_server PRIVATE Threads::Threads)

if(WIN32)
    target_link_libraries(geomaster_server PRIVATE ws2_32)
endif()
