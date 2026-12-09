// SPDX-License-Identifier: GPL-3.0-or-later
#include <QCoreApplication>
#include <QPluginLoader>
#include <QJsonObject>
#include <QDebug>
#include <KPluginFactory>
int main(int argc,char **argv){
    QCoreApplication app(argc,argv);
    if(argc!=2)return 2;
    QPluginLoader loader(QString::fromLocal8Bit(argv[1]));
    const auto meta=loader.metaData().value(QStringLiteral("MetaData")).toObject();
    if(meta.value(QStringLiteral("KPlugin")).toObject().value(QStringLiteral("Id")).toString()!=QStringLiteral("org.pars.motion.titlebar"))return 3;
    if(!loader.load()){qCritical()<<loader.errorString();return 4;}
    if(!qobject_cast<KPluginFactory *>(loader.instance())){qCritical()<<loader.errorString();return 5;}
    qInfo("PARS_TITLEBAR_FACTORY_OK");
    return 0;
}
