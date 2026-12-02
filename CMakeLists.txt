cmake_minimum_required(VERSION 3.16)
project(ParsCapsuleScroll VERSION 0.1.0 LANGUAGES CXX)

# Force Qt 6 versioned targets.
# Avoid conflicts with Qt 5 versionless targets.
set(QT_DEFAULT_MAJOR_VERSION 6)
set(QT_NO_CREATE_VERSIONLESS_TARGETS ON)


set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_AUTOMOC ON)
set(BUILD_SHARED_LIBS ON)
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/lib")

find_package(ECM REQUIRED NO_MODULE)
set(CMAKE_MODULE_PATH ${ECM_MODULE_PATH})
include(KDEInstallDirs)
# KWinConfig loads Qt6, KF6 and effect factory metadata.
# Do not load Qt6::Core separately: this causes duplicate
# versionless alias targets with Debian/Pardus Qt packages.
find_package(Qt6 6.8 REQUIRED COMPONENTS
    Core
    Gui
    Widgets
    DBus
    Quick
)

find_package(KWin 6.3.6 EXACT REQUIRED CONFIG)

kcoreaddons_add_plugin(capsulescroll
    SOURCES capsule_scroll.cpp
    INSTALL_NAMESPACE "kwin/effects/plugins"
)

set_target_properties(capsulescroll PROPERTIES PREFIX "")

target_link_libraries(capsulescroll PRIVATE
    KWin::kwin
)

