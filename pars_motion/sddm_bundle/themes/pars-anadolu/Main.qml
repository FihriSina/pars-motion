import QtQuick 2.15
import QtQuick.Controls.Basic as C

// Pars Motion SDDM. Authentication is handled exclusively by SDDM.
Rectangle {
    id: root
    width: 1600; height: 900
    color: "#081722"
    property int variant: 3
    property string themeTitle: "Anadolu Ufku"
    property color accent: "#10d5cb"
    property color ink: "#f3f5f4"
    property color muted: "#b0c4c9"
    // Power confirmation palette follows this login theme rather than a shared generic dialog.
    readonly property color powerDialogTop: "#e11b3b43"
    readonly property color powerDialogBottom: "#e10c222b"
    readonly property color powerDialogBorder: "#638a87"
    readonly property color powerCancelTop: "#375660"
    readonly property color powerCancelBottom: "#223e47"
    readonly property color powerDivider: "#4b7075"
    readonly property color powerIconBackground: "#2c10d5cb"
    readonly property color powerScrim: "#9907141a"
    readonly property int powerDialogRadius: 18
    readonly property int powerButtonRadius: 9
    readonly property int powerIconRadius: 16
    readonly property int powerAccentHeight: 2
    property bool manualUser: userModel.count === 0 || !userModel.containsAllUsers
    property bool busy: false
    // Icon-only hover: original bitmap color at full strength, dimmed at rest.
    // No animated effect, offscreen layer, or background fill change.
    function iconOpacity(control) { return control.enabled && control.hovered ? 1.0 : 0.76 }
    property bool revealed: false
    property string statusMessage: ""
    property bool failure: false
    property string pendingPower: ""
    property date clockDate: new Date()
    property real designScale: Math.min(width / 1600, height / 900)
    readonly property bool split: variant === 2
    readonly property bool scenic: variant === 3
    readonly property bool minimal: variant === 4
    readonly property bool centeredClock: scenic || minimal
    readonly property bool keyboardAvailable: keyboard.enabled && keyboard.layouts && keyboard.layouts.length > 0
    readonly property string username: manualUser ? manual.text.trim() : users.currentText

    property var choiceControl: null
    property bool initialLayoutResolved: false
    property bool layoutManuallyChosen: false
    // Use only layouts actually exposed by the greeter, preferring Turkish Q.
    function initializeKeyboard() {
        if (initialLayoutResolved || layoutManuallyChosen || !keyboardAvailable || actualLayout < 0) return
        if (password.text.length || busy || choiceControl === layouts) {initialLayoutResolved=true; return}
        var preferred=-1, turkish=-1
        for (var i=0;i<keyboard.layouts.length;++i) {
            var entry=keyboard.layouts[i]
            var code=String(entry.shortName || "").toLowerCase()
            var name=String(entry.longName || "").toLowerCase()
            if (code === "tr" || name.indexOf("turkish")===0 || name.indexOf("türkçe")===0) {
                if (turkish<0) turkish=i
                if (name === "turkish" || name === "türkçe" || /(^|[ (])q([ )-]|$)/i.test(name)) {preferred=i;break}
            }
        }
        if (preferred<0) preferred=turkish
        if (preferred<0) return // native layouts can populate after startup
        initialLayoutResolved=true
        if (actualLayout!==preferred) keyboard.currentLayout=preferred
    }
    onActualLayoutChanged: Qt.callLater(initializeKeyboard)
    onLayoutNamesChanged: Qt.callLater(initializeKeyboard)
    readonly property int actualLayout: keyboardAvailable && keyboard.currentLayout >= 0 && keyboard.currentLayout < keyboard.layouts.length ? keyboard.currentLayout : -1
    readonly property var layoutNames: {
        var names = []
        if (!keyboardAvailable) return names
        for (var i = 0; i < keyboard.layouts.length; ++i) {
            var item = keyboard.layouts[i]
            if (!item) { names.push(qsTr("Bilinmeyen düzen")); continue }
            var name = String(item.longName || item.shortName || "")
            // Preserve variant names: do not mistake Turkish F for Turkish Q.
            if (name === "Turkish" || name === "Turkish (Q)") name = "Türkçe (Q)"
            else if (name === "Turkish (F)") name = "Türkçe (F)"
            else if (name === "English (US)") name = "İngilizce (ABD)"
            else if (name === "English (UK)") name = "İngilizce (Birleşik Krallık)"
            names.push(name)
        }
        return names
    }
    function openChoices(control) {
        if (busy || pendingPower !== "" || !control.enabled || control.count < 2) return
        revealed = false
        choiceControl = control
        choiceList.currentIndex = Math.max(0, control.currentIndex)
        choiceList.forceActiveFocus()
        choiceList.positionViewAtIndex(choiceList.currentIndex, ListView.Contain)
    }
    function closeChoices(restoreFocus) {
        var control = choiceControl
        choiceControl = null
        if (restoreFocus && control) control.forceActiveFocus()
    }
    function acceptChoice(index) {
        var control = choiceControl
        if (!control) return
        closeChoices(false)
        control.choose(index)
        if (!busy) password.forceActiveFocus()
    }
    onKeyboardAvailableChanged: {
        if (!keyboardAvailable && choiceControl === layouts) closeChoices(false)
        if (keyboardAvailable) Qt.callLater(initializeKeyboard)
    }
    function choiceLabel(index) {
        if (!choiceControl || index < 0 || index >= choiceControl.count) return ""
        var name = choiceControl === layouts ? layoutNames[index] : choiceControl.textAt(index)
        if (choiceControl === users) {
            var real = realNames.valueAt(index)
            if (real && String(real).trim() && String(real) !== name)
                return String(real) + " (" + name + ")"
        }
        return name
    }
    function chooseLayout(index) {
        if (!keyboardAvailable || index < 0 || index >= keyboard.layouts.length) return
        layoutManuallyChosen=true; initialLayoutResolved=true
        keyboard.currentLayout = index
        // Only the native value is authoritative. Never pretend a switch succeeded.
        password.forceActiveFocus()
    }

    function submitLogin() {
        if (busy || pendingPower !== "" || choiceControl !== null) return
        if (!username.length) {
            statusMessage = qsTr("Kullanıcı adını girin."); failure = true
            manualUser = true; manual.forceActiveFocus(); return
        }
        if (sessions.currentIndex < 0 || sessions.currentIndex >= sessions.count) {
            statusMessage = qsTr("Kullanılabilir oturum bulunamadı."); failure = true; return
        }
        busy = true; failure = false; statusMessage = qsTr("Oturum açılıyor…")
        revealed = false
        // Do not persist, log or send the password anywhere except the native proxy.
        var secret = password.text
        password.clear()
        sddm.login(username, secret, sessions.currentIndex)
    }
    function resetUser() {
        password.clear(); revealed = false; statusMessage = ""; failure = false
        password.forceActiveFocus()
    }
    function askPower(action) {
        if (busy || choiceControl !== null) return
        pendingPower = action
        revealed = false
        confirmOverlay.visible = true
        cancelPower.forceActiveFocus()
    }
    function doPower() {
        var action = pendingPower
        pendingPower = ""
        confirmOverlay.visible = false
        password.forceActiveFocus()
        if (action === "shutdown" && sddm.canPowerOff) sddm.powerOff()
        else if (action === "restart" && sddm.canReboot) sddm.reboot()
        else if (action === "sleep" && sddm.canSuspend) sddm.suspend()
    }
    Connections {
        target: sddm
        function onLoginFailed() {
            password.clear(); root.revealed = false
            root.busy = false; root.failure = true
            root.statusMessage = qsTr("Oturum açılamadı. Kullanıcı adını ve parolanı kontrol et.")
            password.forceActiveFocus()
        }
        function onLoginSucceeded() {
            root.busy = true; root.failure = false
            root.statusMessage = qsTr("Oturum açılıyor…")
            password.clear(); root.revealed = false
        }
        function onInformationMessage(message) {
            root.statusMessage = message
        }
        function onSocketDisconnected() {
            password.clear(); root.revealed = false
            root.busy = false; root.failure = true
            root.statusMessage = qsTr("SDDM bağlantısı kesildi. Tekrar deneyin.")
        }
    }
    Timer { interval: 1000; repeat: true; running: true; onTriggered: root.clockDate = new Date() }
    Image {
        anchors.fill: parent
        source: "assets/background.jpg"
        fillMode: Image.PreserveAspectCrop
        smooth: true
        cache: true
        asynchronous: false
    }
    // Keep content within the visible area. No continuous animation or GPU blur.
    // Avatar canvas repaints only when its source or dimensions change.
    Item {
        id: stage
        width: 1600; height: 900
        anchors.centerIn: parent
        scale: root.designScale
        transformOrigin: Item.Center
        // Header / brand
        Row {
            x: root.minimal ? (1600 - width) / 2 : 56
            y: root.minimal ? 158 : 34
            spacing: 15
            Image { width: root.minimal ? 70 : 62; height: width; source: "assets/pardus.png"; fillMode: Image.PreserveAspectFit; mipmap: true }
            Rectangle { width: 1; height: 53; color: "#65c3c6"; anchors.verticalCenter: parent.verticalCenter }
            Column {
                anchors.verticalCenter: parent.verticalCenter
                spacing: 4
                Text { text: "Pardus"; color: root.ink; font.pixelSize: 27; font.weight: Font.Medium }
                Text { text: root.minimal ? "" : "KDE Plasma 6"; color: root.muted; font.pixelSize: 16; font.letterSpacing: root.scenic ? 4 : 1 }
            }
            Rectangle { visible: root.minimal; width: 1; height: 53; color: "#54777e"; anchors.verticalCenter: parent.verticalCenter }
            Column {
                visible: root.minimal; anchors.verticalCenter: parent.verticalCenter; spacing: 3
                Text { text: root.themeTitle; color: root.accent; font.pixelSize: 28 }
                Text { text: "KDE Plasma 6"; color: root.muted; font.pixelSize: 17 }
            }
        }
        // Live clock and date
        Column {
            id: clockBlock
            x: root.centeredClock ? (1600 - width) / 2 : 84
            y: root.centeredClock ? 24 : (root.split ? 178 : 419)
            spacing: 2
            Text {
                anchors.horizontalCenter: root.centeredClock ? parent.horizontalCenter : undefined
                text: Qt.formatTime(root.clockDate, "HH:mm")
                font.pixelSize: root.split ? 88 : (root.centeredClock ? 58 : 66)
                font.weight: Font.Light
                color: root.ink
            }
            Text {
                anchors.horizontalCenter: root.centeredClock ? parent.horizontalCenter : undefined
                text: root.clockDate.toLocaleDateString(Qt.locale("tr_TR"), "d MMMM yyyy, dddd")
                color: root.muted; font.pixelSize: root.split ? 25 : 21
            }
            Rectangle { visible: root.split; width: 80; height: 3; color: root.accent }
        }
        Column {
            visible: root.variant === 1 || root.variant === 2
            x: 84; y: root.split ? 405 : 294; spacing: 10
            Text { text: root.split ? qsTr("Pardus’a Hoş Geldiniz") : "Pardus"; color: root.ink; font.pixelSize: root.split ? 32 : 36; font.weight: Font.Medium }
            Text { text: root.split ? qsTr("Özgür ve güvenli bir Linux deneyimi.") : qsTr("PARDUS GİRİŞ EKRANI"); color: root.muted; font.pixelSize: root.split ? 21 : 15; font.letterSpacing: root.split ? 0 : 4 }
            Rectangle { width: 88; height: 3; color: root.accent; visible: !root.split }
            Text { visible: root.split; text: "Pardus  »"; color: root.accent; font.pixelSize: 22; font.italic: true }
        }
        // Static frosted appearance: simple translucent layers rather than GPU effects.
        Rectangle {
            id: card
            enabled: !confirmOverlay.visible
            x: root.split ? 1040 : (1600 - width) / 2
            y: root.minimal ? 254 : (root.scenic ? 169 : 111)
            width: root.split ? 490 : (root.minimal ? 490 : 550)
            height: root.minimal ? 514 : (root.scenic ? 597 : 678)
            radius: 22
            color: root.scenic ? "#df0b2730" : "#ee10242d"
            border.color: "#53747d"; border.width: 1
            Rectangle {
                id: avatar
                width: root.minimal ? 88 : 108; height: width; radius: width / 2
                anchors.horizontalCenter: parent.horizontalCenter; y: root.minimal ? 27 : 38
                gradient: Gradient { GradientStop { position: 0; color: "#28636a" } GradientStop { position: 1; color: "#102c34" } }
                border.color: root.accent; border.width: 1
                // Static circular crop, using the CPU-backed Qt Canvas only on change.
                ParsGlyph { anchors.centerIn: parent; width: parent.width * 0.57; height: width; source: "assets/person.svg"; glyphExtent: 80; fillMode: Image.PreserveAspectFit; mipmap: true }
                Image {
                    id: userAvatarImage
                    visible: false; asynchronous: true
                    source: (!root.manualUser && users.currentIndex >= 0 && users.currentValue) ? users.currentValue : ""
                    onStatusChanged: { if (avatarCanvas && avatarCanvas.available) avatarCanvas.requestPaint() }
                    onSourceChanged: { if (avatarCanvas && avatarCanvas.available) avatarCanvas.requestPaint() }
                }
                Canvas {
                    id: avatarCanvas
                    anchors.fill: parent; anchors.margins: 5
                    contextType: "2d"; renderTarget: Canvas.Image
                    antialiasing: true
                    onAvailableChanged: if (available) requestPaint()
                    onWidthChanged: if (available) requestPaint()
                    onHeightChanged: if (available) requestPaint()
                    onPaint: {
                        var ctx = getContext("2d")
                        if (!ctx) return
                        ctx.reset(); ctx.clearRect(0, 0, width, height)
                        if (userAvatarImage.status !== Image.Ready || root.manualUser) return
                        var sw = userAvatarImage.sourceSize.width
                        var sh = userAvatarImage.sourceSize.height
                        if (sw <= 0 || sh <= 0) return
                        var side = Math.min(sw, sh)
                        ctx.save()
                        ctx.beginPath(); ctx.arc(width / 2, height / 2, Math.min(width, height) / 2 - 0.5, 0, Math.PI * 2); ctx.clip()
                        ctx.drawImage(userAvatarImage, (sw - side) / 2, (sh - side) / 2, side, side, 0, 0, width, height)
                        ctx.restore()
                    }
                }
            }
            // Both the native user list and a manual username entry are available.
            ParsChoice {
                id: users
                x: 40; width: parent.width - 80
                y: avatar.y + avatar.height + 12; height: 42
                visible: !root.manualUser
                enabled: !root.busy
                model: userModel; textRole: "name"; valueRole: "icon"
                currentIndex: userModel.lastIndex >= 0 && userModel.lastIndex < count ? userModel.lastIndex : (count > 0 ? 0 : -1)
                Accessible.name: qsTr("Kullanıcı seçimi")
                font.pixelSize: 21; font.weight: Font.Medium
                palette.text: root.ink; palette.buttonText: root.ink; palette.base: "#15343c"; palette.window: "#15343c"; palette.highlight: "#168f88"; palette.highlightedText: "#ffffff"
                background: Rectangle { radius: 9; color: users.activeFocus ? "#203b43" : "transparent"; border.width: users.activeFocus ? 1 : 0; border.color: root.accent }
                contentItem: Text {
                    text: (realNames.currentValue && realNames.currentValue.toString().trim().length) ? realNames.currentValue : users.currentText
                    color: root.ink; font: users.font
                    horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight; rightPadding: 20
                }
                onActivated: root.resetUser()
            }
            C.ComboBox {
                id: realNames
                visible: false; enabled: false
                model: userModel; textRole: "name"; valueRole: "realName"
                currentIndex: users.currentIndex
            }
            C.TextField {
                id: manual
                x: 40; width: parent.width - 80; y: users.y; height: 42
                visible: root.manualUser; enabled: !root.busy
                text: userModel.lastUser || ""
                placeholderText: qsTr("Kullanıcı adı")
                color: root.ink; placeholderTextColor: root.muted; font.pixelSize: 18; selectByMouse: true
                leftPadding: 14; rightPadding: 14
                background: Rectangle { radius: 10; color: "#142f39"; border.color: manual.activeFocus ? root.accent : "#48676e"; border.width: manual.activeFocus ? 2 : 1 }
                Accessible.name: qsTr("Kullanıcı adı")
                onAccepted: password.forceActiveFocus()
            }
            C.Button {
                id: switchUser
                anchors.horizontalCenter: parent.horizontalCenter; y: users.y + 42
                width: 190; height: 26; visible: userModel.count > 0; enabled: !root.busy
                text: root.manualUser ? qsTr("Kullanıcı listesi") : qsTr("Diğer kullanıcı")
                font.pixelSize: 14
                contentItem: Text { text: switchUser.text; color: switchUser.hovered ? root.accent : root.muted; font: switchUser.font; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                background: Rectangle { radius: 6; color: switchUser.activeFocus ? "#28464c" : "transparent" }
                onClicked: {
                    root.manualUser = !root.manualUser
                    root.resetUser()
                    if (root.manualUser) { manual.clear(); manual.forceActiveFocus() }
                }
            }
            C.TextField {
                id: password
                hoverEnabled: true
                x: 40; width: parent.width - 80; y: users.y + 78; height: 48
                enabled: !root.busy
                placeholderText: qsTr("Parolanızı girin")
                echoMode: root.revealed ? TextInput.Normal : TextInput.Password
                inputMethodHints: Qt.ImhHiddenText | Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
                color: root.ink; placeholderTextColor: root.muted; font.pixelSize: 18
                selectByMouse: true; leftPadding: 49; rightPadding: 53
                focus: true
                Accessible.name: qsTr("Parola")
                background: Rectangle { radius: 13; color: "#142f38"; border.width: password.activeFocus ? 2 : 1; border.color: password.activeFocus ? root.accent : "#54757c" }
                ParsGlyph { x: 15; anchors.verticalCenter: parent.verticalCenter; width: 20; height: 20; source: "assets/lock.svg"; opacity: root.iconOpacity(password) }
                C.Button {
                    id: reveal
                    hoverEnabled: true
                    anchors.right: parent.right; anchors.rightMargin: 7; anchors.verticalCenter: parent.verticalCenter; width: 42; height: 42
                    enabled: !root.busy; Accessible.name: root.revealed ? qsTr("Parolayı gizle") : qsTr("Parolayı göster")
                    background: Rectangle { radius: 9; color: "transparent"; border.width: reveal.visualFocus ? 1 : 0; border.color: root.accent }
                    contentItem: ParsGlyph { source: root.revealed ? "assets/eye-off.svg" : "assets/eye.svg"; opacity: root.iconOpacity(reveal); fillMode: Image.PreserveAspectFit }
                    padding: 10
                    onClicked: { root.revealed = !root.revealed; password.forceActiveFocus() }
                }
                onAccepted: root.submitLogin()
                onTextChanged: { if (text.length) root.initialLayoutResolved=true; if (root.failure) { root.statusMessage = ""; root.failure = false } }
            }
            Text {
                id: statusLine
                x: 42; y: password.y + 60; width: card.width - 84; height: 40
                text: root.statusMessage !== "" ? root.statusMessage : (keyboard.capsLock ? qsTr("Caps Lock açık") : "")
                color: root.failure ? "#ffb4a7" : (root.busy ? root.ink : root.muted); font.pixelSize: 14; wrapMode: Text.WordWrap; elide: Text.ElideRight; maximumLineCount: 2
                textFormat: Text.PlainText
                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                clip: true
                font.weight: root.busy ? Font.Medium : Font.Normal
                Accessible.name: text
            }
            // The action retains its original size and label during authentication.
            C.Button {
                id: login
                hoverEnabled: true
                x: 40; width: card.width - 80; height: 48
                y: root.centeredClock ? password.y + 102 : layouts.y + (layouts.visible ? 62 : 6)
                enabled: !root.busy && sessions.count > 0
                text: root.variant === 1 ? qsTr("Giriş Yap") : qsTr("Oturum Aç")
                font.pixelSize: 19; font.weight: Font.Medium
                background: Rectangle {
                    radius: 13; border.color: login.activeFocus ? "#e6fffd" : "#36e6d7"; border.width: login.activeFocus ? 2 : 1
                    opacity: root.busy ? 0.82 : (login.enabled ? 1 : 0.55)
                    gradient: Gradient { GradientStop { position: 0; color: login.down ? "#0da69d" : (login.hovered ? "#4bf1de" : "#13e0d2") } GradientStop { position: 1; color: "#0cbab1" } }
                }
                contentItem: Text { text: login.text; font: login.font; color: "#06252a"; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
                onClicked: root.submitLogin()
            }
            ParsChoice {
                id: sessions
                x: 40; width: card.width - 80; height: 46
                y: root.centeredClock ? login.y + 68 : password.y + 102
                enabled: !root.busy; model: sessionModel; textRole: "name"
                currentIndex: sessionModel.lastIndex >= 0 && sessionModel.lastIndex < count ? sessionModel.lastIndex : (count > 0 ? 0 : -1)
                font.pixelSize: 15; Accessible.name: qsTr("Oturum seçimi")
                palette.text: root.ink; palette.buttonText: root.ink; palette.base: "#15343c"; palette.window: "#15343c"; palette.highlight: "#168f88"; palette.highlightedText: "#ffffff"
                background: Rectangle { radius: 9; color: "#1a343d"; border.color: sessions.activeFocus ? root.accent : "#4a656c"; border.width: sessions.activeFocus ? 2 : 1 }
                contentItem: Text { text: qsTr("Oturum: ") + (sessions.currentIndex >= 0 ? sessions.currentText : qsTr("Yok")); leftPadding: 42; rightPadding: 30; font: sessions.font; color: root.ink; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
                ParsGlyph { x: 12; anchors.verticalCenter: parent.verticalCenter; width: 20; height: 20; source: "assets/monitor.svg"; opacity: root.iconOpacity(sessions) }
                onActivated: password.forceActiveFocus()
            }
            ParsChoice {
                id: layouts
                x: 40; width: card.width - 80; height: 46
                y: sessions.y + 54
                visible: root.keyboardAvailable; enabled: !root.busy && root.keyboardAvailable
                model: root.layoutNames
                externallyControlled: true
                currentIndex: root.actualLayout
                font.pixelSize: 15; Accessible.name: qsTr("Klavye düzeni")
                palette.text: root.ink; palette.buttonText: root.ink; palette.base: "#15343c"; palette.window: "#15343c"; palette.highlight: "#168f88"; palette.highlightedText: "#ffffff"
                background: Rectangle { radius: 9; color: "#1a343d"; border.color: layouts.activeFocus ? root.accent : "#4a656c"; border.width: layouts.activeFocus ? 2 : 1 }
                contentItem: Text { text: qsTr("Klavye: ") + (root.actualLayout >= 0 ? root.layoutNames[root.actualLayout] : qsTr("Algılanıyor")); leftPadding: 42; rightPadding: 30; font: layouts.font; color: root.ink; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
                ParsGlyph { x: 12; anchors.verticalCenter: parent.verticalCenter; width: 20; height: 20; source: "assets/keyboard.svg"; opacity: root.iconOpacity(layouts) }
                onActivated: function(index) { root.chooseLayout(index) }
            }
            Rectangle { visible: !root.centeredClock; x: 40; width: card.width - 80; height: 1; y: card.height - 86; color: "#35575e" }
            Row {
                visible: !root.centeredClock; anchors.horizontalCenter: parent.horizontalCenter; y: card.height - 79; spacing: 10
                PowerButton { label: qsTr("Kapat"); asset: "power"; visible: sddm.canPowerOff; onClicked: root.askPower("shutdown") }
                PowerButton { label: qsTr("Yeniden Başlat"); asset: "reboot"; visible: sddm.canReboot; onClicked: root.askPower("restart") }
                PowerButton { label: qsTr("Uyku Modu"); asset: "sleep"; visible: sddm.canSuspend; onClicked: root.askPower("sleep") }
            }
        }
        Row {
            visible: root.centeredClock
            enabled: !confirmOverlay.visible
            anchors.horizontalCenter: parent.horizontalCenter; y: 801; spacing: 30
            PowerButton { label: qsTr("Askıya Al"); asset: "sleep"; visible: sddm.canSuspend; onClicked: root.askPower("sleep") }
            PowerButton { label: qsTr("Yeniden Başlat"); asset: "reboot"; visible: sddm.canReboot; onClicked: root.askPower("restart") }
            PowerButton { label: qsTr("Bilgisayarı Kapat"); asset: "power"; visible: sddm.canPowerOff; onClicked: root.askPower("shutdown") }
        }
        Text { visible: root.scenic; x: 52; y: 851; text: "Pardus  /  KDE Plasma 6"; font.pixelSize: 16; color: root.muted }
        Text { visible: root.scenic; anchors.right: parent.right; anchors.rightMargin: 52; y: 851; text: root.themeTitle; font.pixelSize: 19; font.italic: true; font.letterSpacing: 3; color: root.ink }
        FocusScope {
            id: choiceOverlay
            anchors.fill: parent; z: 40
            visible: root.choiceControl !== null
            MouseArea { anchors.fill: parent; onClicked: root.closeChoices(true) }
            Rectangle {
                id: choicePanel
                property point origin: root.choiceControl ? root.choiceControl.mapToItem(stage, 0, 0) : Qt.point(0, 0)
                property real below: root.choiceControl ? stage.height - origin.y - root.choiceControl.height - 22 : 0
                property real above: origin.y - 22
                property real desired: root.choiceControl ? Math.min(6, root.choiceControl.count) * 48 + 64 : 0
                width: root.choiceControl ? Math.min(root.choiceControl.width, stage.width - 24) : 0
                height: root.choiceControl ? Math.min(desired, Math.max(112, below, above), stage.height-24) : 0
                x: Math.max(12, Math.min(origin.x, stage.width - width - 12))
                y: root.choiceControl ? Math.max(12, Math.min(stage.height-height-12, below >= desired || below >= above ? origin.y + root.choiceControl.height + 6 : origin.y - height - 6)) : 0
                radius: 13; color: "#112b34"; border.width: 1; border.color: root.accent; clip: true
                MouseArea { anchors.fill: parent }
                ListView {
                    id: choiceList
                    anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                    anchors.margins: 6; anchors.bottom: choiceConfirm.top
                    model: root.choiceControl ? root.choiceControl.count : 0
                    clip: true; boundsBehavior: Flickable.StopAtBounds
                    keyNavigationEnabled: false
                    currentIndex: -1
                    delegate: Rectangle {
                        id: option
                        required property int index
                        width: choiceList.width; height: 48; radius: 7
                        color: optionMouse.containsMouse || choiceList.currentIndex === option.index ? "#2a5058" : "#112b34"
                        Accessible.role: Accessible.Button
                        Accessible.name: root.choiceLabel(index)
                        Accessible.onPressAction: root.acceptChoice(index)
                        Text {
                            anchors.fill: parent
                            text: root.choiceLabel(option.index); color: root.ink; font.pixelSize: 18
                            verticalAlignment: Text.AlignVCenter; leftPadding: 10; rightPadding: 28
                            elide: Text.ElideRight
                        }
                        Text {
                            anchors.right: parent.right; anchors.rightMargin: 9; anchors.verticalCenter: parent.verticalCenter
                            text: "\u2713"; color: root.accent; font.pixelSize: 19
                            visible: root.choiceControl !== null && root.choiceControl.currentIndex === option.index
                        }
                        MouseArea {
                            id: optionMouse
                            anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: { choiceList.currentIndex=option.index; root.acceptChoice(option.index) }
                        }
                    }
                    C.ScrollBar.vertical: C.ScrollBar { policy: C.ScrollBar.AsNeeded }
                    Keys.priority: Keys.BeforeItem
                    Keys.onPressed: function(event) {
                        if (event.key === Qt.Key_Escape) root.closeChoices(true)
                        else if (event.key === Qt.Key_Up) currentIndex = Math.max(0, currentIndex - 1)
                        else if (event.key === Qt.Key_Down) currentIndex = Math.min(count - 1, currentIndex + 1)
                        else if (event.key === Qt.Key_Home) currentIndex = 0
                        else if (event.key === Qt.Key_End) currentIndex = count - 1
                        else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space) root.acceptChoice(currentIndex)
                        else if (event.key !== Qt.Key_Tab && event.key !== Qt.Key_Backtab) return
                        event.accepted = true
                        if (currentIndex >= 0) positionViewAtIndex(currentIndex, ListView.Contain)
                    }
                }
                C.Button {
                    id: choiceConfirm
                    objectName: "choiceConfirm"
                    anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                    anchors.margins: 6; height: 46
                    text: qsTr("Seç")
                    enabled: choiceList.currentIndex >= 0 && choiceList.currentIndex < choiceList.count
                    focusPolicy: Qt.NoFocus
                    background: Rectangle { radius: 8; color: choiceConfirm.hovered ? "#75e5db" : root.accent; opacity: choiceConfirm.enabled ? 1 : .45 }
                    contentItem: Text { text: choiceConfirm.text; color: "#06252a"; font.pixelSize: 16; font.weight: Font.Medium; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                    onClicked: root.acceptChoice(choiceList.currentIndex)
                }
            }
        }
        // Theme-matched power confirmation: action icon, palette and geometry follow this SDDM theme.
        Rectangle {
            id: confirmOverlay
            anchors.fill: parent
            z: 30
            color: root.powerScrim
            visible: false
            focus: visible
            MouseArea { anchors.fill: parent }
            Keys.onEscapePressed: {
                root.pendingPower = ""; confirmOverlay.visible = false; password.forceActiveFocus()
            }
            Rectangle {
                id: powerDialog
                anchors.centerIn: parent
                width: Math.min(520, parent.width - 40)
                height: 244
                radius: root.powerDialogRadius
                border.color: root.powerDialogBorder
                border.width: 1
                clip: true
                gradient: Gradient {
                    GradientStop { position: 0; color: root.powerDialogTop }
                    GradientStop { position: 1; color: root.powerDialogBottom }
                }
                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    height: root.powerAccentHeight
                    color: root.accent
                    radius: root.powerDialogRadius
                }
                Rectangle {
                    x: 24; y: 25; width: 56; height: 56
                    radius: root.powerIconRadius
                    color: root.powerIconBackground
                    border.color: root.powerDialogBorder
                    border.width: 1
                    Image {
                        id: powerActionIcon
                        anchors.centerIn: parent
                        width: 30; height: 30
                        source: root.pendingPower === "shutdown" ? "assets/power.svg"
                              : (root.pendingPower === "restart" ? "assets/reboot.svg" : "assets/sleep.svg")
                        sourceSize.width: 64; sourceSize.height: 64
                        fillMode: Image.PreserveAspectFit
                        smooth: true
                    }
                }
                Text {
                    x: 98; y: 27; width: parent.width - 124; height: 30
                    text: qsTr("Güç işlemi")
                    color: root.ink
                    font.pixelSize: 21
                    font.weight: Font.DemiBold
                    verticalAlignment: Text.AlignVCenter
                }
                Text {
                    x: 98; y: 62; width: parent.width - 124; height: 58
                    text: root.pendingPower === "shutdown" ? qsTr("Bilgisayar kapatılsın mı?")
                        : (root.pendingPower === "restart" ? qsTr("Bilgisayar yeniden başlatılsın mı?")
                        : qsTr("Bilgisayar askıya alınsın mı?"))
                    color: root.ink
                    wrapMode: Text.WordWrap
                    font.pixelSize: 18
                    verticalAlignment: Text.AlignVCenter
                }
                Rectangle {
                    x: 24; y: 143; width: parent.width - 48; height: 1
                    color: root.powerDivider
                }
                C.Button {
                    id: cancelPower
                    x: 24; y: 170; width: (parent.width - 60) / 2; height: 48
                    text: qsTr("Vazgeç")
                    hoverEnabled: true
                    contentItem: Text {
                        text: cancelPower.text
                        color: root.ink
                        font.pixelSize: 17
                        font.weight: Font.Medium
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    background: Rectangle {
                        radius: root.powerButtonRadius
                        gradient: Gradient {
                            GradientStop { position: 0; color: cancelPower.down ? Qt.darker(root.powerCancelTop, 1.12) : (cancelPower.hovered ? Qt.lighter(root.powerCancelTop, 1.10) : root.powerCancelTop) }
                            GradientStop { position: 1; color: root.powerCancelBottom }
                        }
                        border.color: cancelPower.activeFocus ? root.accent : root.powerDialogBorder
                        border.width: cancelPower.activeFocus ? 2 : 1
                    }
                    KeyNavigation.tab: confirmPower; KeyNavigation.backtab: confirmPower
                    onClicked: { root.pendingPower = ""; confirmOverlay.visible = false; password.forceActiveFocus() }
                }
                C.Button {
                    id: confirmPower
                    x: parent.width - width - 24; y: 170
                    width: (parent.width - 60) / 2; height: 48
                    text: qsTr("Onayla")
                    hoverEnabled: true
                    contentItem: Text {
                        text: confirmPower.text
                        color: "#06252a"
                        font.pixelSize: 17
                        font.weight: Font.DemiBold
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    background: Rectangle {
                        radius: root.powerButtonRadius
                        color: confirmPower.down ? Qt.darker(root.accent, 1.10) : (confirmPower.hovered ? Qt.lighter(root.accent, 1.08) : root.accent)
                        border.color: confirmPower.activeFocus ? "#ffffff" : root.accent
                        border.width: confirmPower.activeFocus ? 2 : 1
                    }
                    KeyNavigation.tab: cancelPower; KeyNavigation.backtab: cancelPower
                    onClicked: root.doPower()
                }
            }
        }
    }
    // A local list stays in the same scaled scene as every other control.
    // The hidden ComboBox is only a model adapter; its popup is never used.
    component ParsChoice: C.Button {
        id: control
        hoverEnabled: true
        property var model
        property string textRole: ""
        property string valueRole: ""
        property alias currentIndex: adapter.currentIndex
        readonly property int count: adapter.count
        readonly property string currentText: adapter.currentText
        readonly property var currentValue: adapter.currentValue
        property bool externallyControlled: false
        signal activated(int index)
        function textAt(index) { return adapter.textAt(index) }
        function choose(index) {
            if (index < 0 || index >= count || !enabled) return
            if (!externallyControlled) currentIndex = index
            activated(index)
        }
        padding: 0
        onClicked: root.openChoices(control)
        C.ComboBox {
            id: adapter
            visible: false; enabled: false; activeFocusOnTab: false
            model: control.model; textRole: control.textRole; valueRole: control.valueRole
        }
        Text {
            anchors.right: parent.right; anchors.rightMargin: 12
            anchors.verticalCenter: parent.verticalCenter
            text: "\u2304"; font.pixelSize: 19; color: control.enabled && control.hovered ? Qt.lighter(root.muted, 1.25) : root.muted
            visible: control.count > 1
        }
    }
    component ParsGlyph: Image {
        property real glyphExtent: 32
        smooth: true
        fillMode: Image.PreserveAspectFit
        sourceSize.width: Math.min(512, Math.ceil(glyphExtent * Math.max(1, root.designScale) * 2))
        sourceSize.height: Math.min(512, Math.ceil(glyphExtent * Math.max(1, root.designScale) * 2))
    }
    component PowerButton: C.Button {
        id: powerButton
        hoverEnabled: true
        property string label: ""
        property string asset: "power"
        width: root.centeredClock ? 172 : 133; height: 66
        enabled: !root.busy; Accessible.name: label
        background: Rectangle { radius: 9; color: "transparent"; border.width: powerButton.visualFocus ? 1 : 0; border.color: root.accent }
        contentItem: Column {
            spacing: 5
            ParsGlyph { anchors.horizontalCenter: parent.horizontalCenter; width: 28; height: 28; source: "assets/" + powerButton.asset + ".svg"; opacity: root.iconOpacity(powerButton); fillMode: Image.PreserveAspectFit }
            Text { anchors.horizontalCenter: parent.horizontalCenter; text: powerButton.label; font.pixelSize: 15; color: root.ink }
        }
    }
    Component.onCompleted: {
        Qt.callLater(initializeKeyboard)
        if (root.manualUser && !manual.text.length) manual.forceActiveFocus()
        else password.forceActiveFocus()
    }
}
