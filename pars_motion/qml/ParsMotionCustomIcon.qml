// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick

// Lazily instantiate only configured artwork. The immutable image texture
// does not follow Dock Wave zoom or animation phase. Never hide the fallback
// before both the loader and image are ready.
Loader {
    id: customArtwork
    property string artworkUrl: ""
    readonly property bool ready: status === Loader.Ready && !!item && item.status === Image.Ready && artworkUrl !== ""
    readonly property real paintedWidth: ready ? item.paintedWidth : 0
    readonly property real paintedHeight: ready ? item.paintedHeight : 0
    active: artworkUrl !== ""
    visible: ready
    sourceComponent: Image {
        source: customArtwork.artworkUrl
        asynchronous: true
        cache: true
        fillMode: Image.PreserveAspectFit
        smooth: true
        mipmap: true
        // Importer bounds both dimensions to 512, preserving aspect ratio.
        // Do not set sourceSize from a changing viewport (would trigger reload).
    }
}
