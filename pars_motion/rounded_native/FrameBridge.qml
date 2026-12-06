import QtQuick
import "ParsRoundedFrame" 1.0 as RoundedNative

// Loaded only for the verified, open Control Station popup.
Item {
    id: bridge
    visible: false
    width: 0; height: 0
    readonly property Item representation: parent && parent.parsRepresentation !== undefined ? parent.parsRepresentation : null
    readonly property Item owner: parent && parent.parsOwner !== undefined ? parent.parsOwner : null
    readonly property Item frame: parent && parent.parsFrame !== undefined ? parent.parsFrame : null
    readonly property bool applied: adapter.applied
    readonly property string nativeRevision: adapter.revision
    RoundedNative.FrameController { id: adapter }
    function configure() {
        if (representation && owner && frame)
            adapter.configure(representation, owner, frame, Qt.resolvedUrl("ParsRoundedFrameV17.svg"));
        else adapter.clear();
    }
    onRepresentationChanged: Qt.callLater(configure)
    onOwnerChanged: Qt.callLater(configure)
    onFrameChanged: Qt.callLater(configure)
    Component.onCompleted: Qt.callLater(configure)
    Component.onDestruction: adapter.clear()
}
