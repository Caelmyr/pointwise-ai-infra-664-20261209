"""Dispatch typed calibration and readback requests through the same archive."""
import json

from clockbar.book import BookError, Checkpoint, ClockBook
from clockbar.clock import CatalogShelf, ClockFit
from clockbar.clock.contracts import ClockError
from clockbar.certification.contracts import Certificate

from .contracts import (Calibrate, Export, LoadCatalog, Project, ProjectTrace, Read,
                        RemoveCatalog, Restore, UseCatalog, WireError, incoming, parse)


class Workbench:
    def __init__(self, fit=None, book=None, catalogs=None):
        self.fit = ClockFit() if fit is None else fit
        self.book = ClockBook() if book is None else book
        self.catalogs = CatalogShelf() if catalogs is None else catalogs

    def handle(self, request):
        if isinstance(request,Calibrate):
            self.book.available(request.name)
            certificate = Certificate.from_fit(self.fit.fit(request.settings))
            self.book.save(request.name,certificate)
            return {'calibrated':request.name}
        if isinstance(request,UseCatalog):
            catalog = self.catalogs.find(request.catalog)
            settings = catalog.settings(request.codes,request.probe)
            return self.handle(Calibrate(request.name,settings))
        if isinstance(request,LoadCatalog):
            self.catalogs.install(request.name,request.catalog)
            return {'catalog':request.name,'anchors':len(request.catalog.anchors)}
        if isinstance(request,RemoveCatalog):
            self.catalogs.remove(request.name)
            return {'removed_catalog':request.name}
        if isinstance(request,ProjectTrace):
            published = self.book.find(request.name)
            if request.summary:
                return published.summarize_trace(request.ticks)
            return published.project_trace(request.ticks)
        if isinstance(request,Export):
            stored = self.book.find(request.name)
            return {'id':request.name,'checkpoint':Checkpoint(stored.certificate).to_wire()}
        if isinstance(request,Restore):
            self.book.save(request.name,request.checkpoint.certificate)
            return {'restored':request.name}
        if isinstance(request,Read):
            return self.book.find(request.name).read()
        if isinstance(request,Project):
            return self.book.find(request.name).project(request.tick)
        raise WireError('unknown operation')


def run(stdin,stdout,workbench=None):
    service = Workbench() if workbench is None else workbench
    for raw in incoming(stdin):
        if raw is None:
            reply = {'error':'request line exceeds 8 MiB'}
        else:
            try:
                reply = service.handle(parse(raw))
            except (ClockError,BookError,WireError) as failure:
                reply = {'error':str(failure)}
        stdout.write(json.dumps(reply,separators=(',',':'))+'\n')
        stdout.flush()
