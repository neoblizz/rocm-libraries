################################################################################
#
# Copyright (C) 2025 Advanced Micro Devices, Inc. All rights reserved.
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#
################################################################################

from ...Common.Utilities import elineno
from ...Common.ValidParameters import makeValidWorkGroups
from ..Utilities import reject

def validateWorkGroup(solution: dict):
    assert "WorkGroup" in solution, elineno()
    validWorkGroups = makeValidWorkGroups()
    assert solution["WorkGroup"] in validWorkGroups, elineno()
    return True

def rejectUnlistedWorkGroup(workGroup: list, solution, printSolutionRejectionReason: bool = True) -> bool:
    """
    Reject a derived solution if the registry does not list the WorkGroup it was derived with.

    The registry checks a requested WorkGroup. A 9-item MatrixInstruction replaces the request
    with the one its wave group gives, which the registry has not seen.

    Args:
        workGroup: The WorkGroup the solution was derived with.
        solution: The derived Solution.
        printSolutionRejectionReason: If True, print the rejection reason.

    Returns:
        True if the solution was rejected, False otherwise.
    """
    if workGroup in makeValidWorkGroups():
        return False
    return reject(solution.getAttributes(), printSolutionRejectionReason,
                  "WorkGroup %s (%u threads) is not a valid WorkGroup" % (workGroup, solution["NumThreads"]))
